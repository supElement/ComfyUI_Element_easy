# Element_LoadLoraCurve.py —— 按归一化深度曲线加载 LoRA 的分层权重节点。
# 曲线 y = 该 block 的权重倍率（0~1，1.0 = 满权重），
# 每层实际强度 = strength_model × y；非 block 层由可选 extras 提供倍率，
# 未接时按 1.0（满权重）处理。兼容的模型家族与 Model Merge (Curve) 相同。

import json
import os

import comfy.lora
import comfy.lora_convert
import comfy.utils
import folder_paths
from aiohttp import web
from server import PromptServer

from ..element_easy.merge_common import (
    FAMILIES,
    _DIFFUSION,
    match_ratio,
    prepare_ratios,
)

DEFAULT_GRAPH = json.dumps({
    "points": [{"x": 0.0, "y": 1.0}, {"x": 1.0, "y": 1.0}],
    "mode": "curve",
})


def _diffusion_keys(model):
    """取模型 diffusion_model 的键（用于探测各段实际 block 数）。"""
    if hasattr(model, "model_state_dict"):
        return list(model.model_state_dict(_DIFFUSION).keys())
    return [k for k in model.model.state_dict().keys() if k.startswith(_DIFFUSION)]


def _patch_key_name(key):
    # 切片 LoRA 的键是 (模型键, 切片) 元组，前缀匹配取模型键
    return key[0] if isinstance(key, tuple) else key


def apply_lora_curve(model, lora_sd, model_type, graph_data, strength_model=1.0, extras=None):
    """把 lora_sd 按曲线分层施加到 model 的克隆上，返回 (model, total, applied, groups)。"""
    key_map = comfy.lora.model_lora_keys_unet(model.model, {})
    lora = comfy.lora_convert.convert_lora(lora_sd)
    loaded = comfy.lora.load_lora(lora, key_map)

    ratios = prepare_ratios(model_type, _diffusion_keys(model), graph_data, extras)

    # 每个键的最终强度 = strength_model × 对应层倍率；相同强度的键合并为一次 add_patches。
    groups = {}
    applied = 0
    for key in loaded:
        name = _patch_key_name(key)
        if name.startswith(_DIFFUSION):
            ratio = match_ratio(name[len(_DIFFUSION):], ratios)
        else:
            ratio = 1.0
        strength = strength_model * ratio
        if strength == 0.0:
            continue
        groups.setdefault(strength, []).append(key)
        applied += 1

    merged = model.clone()
    for strength, keys in groups.items():
        merged.add_patches({k: loaded[k] for k in keys}, strength)
    return merged, len(loaded), applied, len(groups)


class Element_LoadLoraCurve:
    def __init__(self):
        self.loaded_lora = None

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL", {
                    "tooltip": "Base model to load the LoRA onto | 要加载 LoRA 的基础模型",
                }),
                "lora_name": (folder_paths.get_filename_list("loras"), {
                    "tooltip": "LoRA file to load | 要加载的 LoRA 文件",
                }),
                "strength_model": ("FLOAT", {
                    "default": 1.0, "min": -100.0, "max": 100.0, "step": 0.01,
                    "tooltip": "Global LoRA strength, multiplied by curve y | LoRA 总强度，与曲线 y 相乘",
                }),
                "model_type": (list(FAMILIES.keys()), {
                    "default": "Krea2",
                    "tooltip": "Model family, same as Model Merge (Curve) | 模型家族，与 Model Merge (Curve) 相同",
                }),
                "graph_data": ("STRING", {
                    "default": DEFAULT_GRAPH, "multiline": True,
                    "tooltip": "Depth curve JSON, y = per-block weight multiplier | 深度曲线 JSON，y = 各 block 权重倍率",
                }),
            },
            "optional": {
                "extras": ("EE_MM_EXTRAS", {
                    "tooltip": "Non-block layer weights from an Extras node | 来自 Extras 节点的非 block 层权重",
                }),
            },
        }

    RETURN_TYPES = ("MODEL",)
    RETURN_NAMES = ("model",)
    FUNCTION = "load_lora"
    CATEGORY = "Element_easy/lora"
    DESCRIPTION = (
        "按归一化深度曲线调整 LoRA 分层权重：y = 该 block 的权重倍率（1.0 = 满权重），"
        "实际强度 = strength_model × y。兼容的模型家族与 Model Merge (Curve) 相同；"
        "非 block 层可接对应的 Model Merge <家族> Extras 节点提供倍率，未连接时全为 1.0。"
    )

    def load_lora(self, model, lora_name, strength_model=1.0, model_type="Krea2",
                  graph_data=DEFAULT_GRAPH, extras=None):
        if strength_model == 0:
            return (model,)

        lora_path = folder_paths.get_full_path_or_raise("loras", lora_name)
        lora = None
        lora_metadata = None
        if self.loaded_lora is not None:
            if self.loaded_lora[0] == lora_path:
                lora = self.loaded_lora[1]
                lora_metadata = self.loaded_lora[2] if len(self.loaded_lora) > 2 else None
            else:
                self.loaded_lora = None

        if lora is None:
            lora, lora_metadata = comfy.utils.load_torch_file(
                lora_path, safe_load=True, return_metadata=True
            )
            self.loaded_lora = (lora_path, lora, lora_metadata)

        merged, total, applied, groups = apply_lora_curve(
            model, lora, model_type, graph_data, strength_model, extras
        )

        if total == 0:
            print(
                f"[Element_LoadLoraCurve] 警告: {lora_name} 没有匹配到任何模型权重"
                f"（model_type={model_type} 是否正确？）"
            )
        else:
            print(
                f"[Element_LoadLoraCurve] {lora_name} | {model_type} | "
                f"strength={strength_model} | 施加 {applied}/{total} 键，{groups} 个强度组"
            )

        if lora_metadata:
            merged.set_attachments("lora_metadata", lora_metadata)
        return (merged,)


NODE_CLASS_MAPPINGS = {
    "Element_LoadLoraCurve": Element_LoadLoraCurve,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "Element_LoadLoraCurve": "Load Lora (Curve)",
}


# ==========================================
# 预设文件存储 API（独立于 Model Merge (Curve) 预设）
# ==========================================

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
presets_dir = os.path.join(base_dir, "presets")
presets_file = os.path.join(presets_dir, "Load_Lora_Curve_presets.json")

if not os.path.exists(presets_dir):
    os.makedirs(presets_dir, exist_ok=True)


@PromptServer.instance.routes.get("/element_easy/load_lora_curve_presets")
async def get_load_lora_presets(request):
    if os.path.exists(presets_file):
        try:
            with open(presets_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return web.json_response(data)
        except Exception as e:
            print(f"[Element_LoadLoraCurve] 读取预设文件失败: {e}")
    return web.json_response([])


@PromptServer.instance.routes.post("/element_easy/load_lora_curve_presets")
async def save_load_lora_presets(request):
    try:
        data = await request.json()
        with open(presets_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return web.json_response({"status": "success"})
    except Exception as e:
        print(f"[Element_LoadLoraCurve] 保存预设文件失败: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=500)