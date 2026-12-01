import math

import torch
import comfy.audio


class AudioFPSConvert:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
                "source_fps": ("FLOAT", {"default": 25.0, "min": 1.0, "max": 240.0, "step": 0.001,
                                         "display": "number"}),
                "fps": ("FLOAT", {"default": 24.0, "min": 1.0, "max": 240.0, "step": 0.001,
                                  "display": "number"}),
                "keep_pitch": ("BOOLEAN", {"default": True,
                                           "label_on": "Keep pitch", "label_off": "Tape"}),
            }
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "convert"
    CATEGORY = "Element_easy/audio"

    def convert(self, audio, source_fps, fps, keep_pitch):
        wave = audio["waveform"]
        sample_rate = int(audio["sample_rate"])
        # 帧数不变时，帧率比就是时长比：25fps -> 24fps 时长乘以 25/24
        factor = float(source_fps) / float(fps)
        if wave.shape[-1] < 2 or abs(factor - 1.0) < 1e-9:
            return (audio,)

        target = max(1, int(round(wave.shape[-1] * factor)))
        if keep_pitch:
            out = self._stretch(wave, factor, sample_rate, target)
        else:
            out = self._tape(wave, factor, sample_rate)
        return ({"waveform": out, "sample_rate": sample_rate},)

    @staticmethod
    def _stretch(wave, factor, sample_rate, target):
        """相位声码器时间伸缩，保持音高。"""
        n_fft = 512
        while n_fft < sample_rate * 0.04 and n_fft < 4096:
            n_fft *= 2
        hop = n_fft // 4
        shape = wave.shape
        flat = wave.reshape(-1, shape[-1]).float()
        window = torch.hann_window(n_fft, device=flat.device, dtype=flat.dtype)
        spec = torch.stft(flat, n_fft, hop, window=window, center=True, return_complex=True)
        if spec.shape[-1] < 2:
            return AudioFPSConvert._tape(wave, factor, sample_rate)

        mag = spec.abs()
        phase = torch.angle(spec)
        expected = (2 * math.pi * hop / n_fft) * torch.arange(
            spec.shape[-2], device=flat.device, dtype=flat.dtype)[:, None]
        delta = phase[..., 1:] - phase[..., :-1] - expected
        delta -= 2 * math.pi * torch.round(delta / (2 * math.pi))

        rate = 1.0 / factor
        steps = torch.arange(int(math.ceil(target / hop)) + 2,
                             device=flat.device, dtype=torch.float64) * rate
        idx = steps.floor().clamp(max=spec.shape[-1] - 2).long()
        alpha = (steps - idx.to(torch.float64)).to(flat.dtype)
        gain = mag[..., idx] * (1 - alpha) + mag[..., idx + 1] * alpha
        # 相位按真实频率逐帧累积，速度变化而音高不变
        advance = expected + delta[..., idx]
        advance[..., 0] = 0
        out_spec = torch.polar(gain, phase[..., :1] + torch.cumsum(advance, dim=-1))
        out = torch.istft(out_spec, n_fft, hop, window=window, center=True, length=target)
        return out.reshape(*shape[:-1], out.shape[-1]).to(wave.dtype)

    @staticmethod
    def _tape(wave, factor, sample_rate):
        """整体变速不保调（磁带效果），重采样回原采样率。"""
        assumed = int(round(sample_rate / factor))
        if assumed == sample_rate:
            return wave
        return comfy.audio.resample(wave, assumed, sample_rate)
