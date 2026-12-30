# element_easy/user_paths.py —— 扩展用户数据（预设等）在 ComfyUI/user/element_easy 下的路径。
# 与扩展源码目录分离，更新/重装扩展不会覆盖用户预设。

import os
import shutil

import folder_paths


def get_user_data_dir(*parts):
    """返回并创建 ComfyUI/user/element_easy/<parts...>。"""
    d = os.path.join(folder_paths.get_user_directory(), "element_easy", *parts)
    os.makedirs(d, exist_ok=True)
    return d


def get_preset_file(filename):
    """返回 ComfyUI/user/element_easy/presets/<filename>。

    首次调用时若新位置不存在、而扩展旧 presets/<filename> 存在，
    自动把旧文件迁移到用户目录（旧目录变空时一并移除）。
    """
    presets_dir = get_user_data_dir("presets")
    target = os.path.join(presets_dir, filename)

    if not os.path.exists(target):
        ext_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        legacy = os.path.join(ext_dir, "presets", filename)
        if os.path.isfile(legacy):
            try:
                shutil.move(legacy, target)
                print(f"[Element_easy] 已迁移预设文件: {legacy} -> {target}")
                legacy_dir = os.path.dirname(legacy)
                try:
                    if not os.listdir(legacy_dir):
                        os.rmdir(legacy_dir)
                except OSError:
                    pass
            except Exception as e:
                print(f"[Element_easy] 迁移预设文件失败（将直接使用新位置）: {e}")

    return target