# Load Lora (Curve) 使用说明

加载 LoRA，并用一条深度曲线调整各个 block 的权重：曲线决定每个 block 吃多少 LoRA。

**类别**：`Element_easy/lora`，输出：`model`（MODEL）

---

## 一、节点与接法

    model ──► Load Lora (Curve) ──► model
                lora_name = LoRA 文件
                strength_model = 总强度
                model_type = 对应模型
                可选：Model Merge <家族> Extras ──► extras

- **Load Lora (Curve)**：加载并施加 LoRA，曲线覆盖主 block 栈，输出可直接接采样器或继续串联其他 LoRA / 合并节点。
- **extras（可选）**：非 block 层（如 Krea2 的 `txtfusion.*`、`first`、`last` 等）的倍率，复用 `Model Merge <家族> Extras` 节点，不需要另接合并节点。

## 二、曲线怎么读

- 横轴 x：归一化深度，0 = 最靠输入，1 = 最靠输出（按该家族的 block 顺序依次排列）。
- 纵轴 y：该 block 的 **LoRA 权重倍率**。`1.0` = 满权重，`0` = 该 block 不加载 LoRA，`0.5` = 半权重。
- **每层实际强度 = strength_model × y**。
- 默认平线 1.0，即等同于标准 Load LoRA（全深度按 strength_model 满权重加载）。
- 画布上的两条虚线是参考线：横线 y=0.5、竖线 x=0.5。
- y=0.5 中线上标有每层采样刻度与层号（0 起，与模型键 `blocks.N` 的 N 对应；Auraflow / SDXL 多段模型为按段依次采样的顺序序号）：节点够宽时全部显示，变窄时自动按 1→2→4→5→10… 抽稀（先只显示偶数，再更稀），末层不与前一个数字相挤时也会补上。
- 曲线下方的预览框按 `strength_model × y` 实时列出各 block 的实际权重（WAN 2.1 固定按 40 blocks 预览）。

**操作**

| 操作 | 效果 |
|---|---|
| 左键点空白处 | 在曲线上插入一个点并进入拖动 |
| 拖动圆点 | 调整该深度权重倍率（首尾点只能改 y） |
| 右键点中间的点 | 删除该点 |
| `Ctrl+Z` | 撤销上一步 |
| `curve` / `straight` | 切换曲线 / 直线模式 |
| `reset` | 恢复默认平线 1.0（满权重） |

## 三、Extras 与非 block 层

非 block 层没有深度顺序，不放在曲线上，由 Extras 节点单独给倍率：

- 不接 `extras` 端口时，这些层全部按 1.0 处理（保持满权重，与标准 Load LoRA 一致）。
- 每个滑杆都是 0~1：`1.0` = 满权重，`0` = 不加载该层 LoRA。
- 接了 Extras 时，`model_type` 必须选同一家族，接错会直接报错。
- 同一个 Extras 节点同时适用于 Model Merge (Curve) 和 Load Lora (Curve)，只是 1.0 的含义不同（Merge 中 1.0 = 只取 model1）。

## 四、各家族覆盖范围

与 Model Merge (Curve) 完全一致：

| 家族 | 曲线覆盖的主 block 栈 | Extras 节点 |
|---|---|---|
| Krea2 | `blocks`（最多 28） | Model Merge Krea2 Extras |
| MOSS Image | `layers`（最多 42） | Model Merge MOSS Image Extras |
| Qwen Image | `transformer_blocks`（最多 60） | Model Merge Qwen Image Extras |
| MiniMax H3 | `blocks`（最多 50） | Model Merge MiniMax H3 Extras |
| Auraflow | `double_layers` + `single_layers` | Model Merge Auraflow Extras |
| LTXV | `transformer_blocks`（最多 28） | Model Merge LTXV Extras |
| SDXL | `input_blocks` → `middle_block` → `output_blocks` | Model Merge SDXL Extras |
| WAN 2.1 | `blocks`（30 / 40 自动） | Model Merge WAN 2.1 Extras |

- 运行时按模型实际的 key 探测 block 数量，WAN 2.1 的 30/40 不需要手选；预览框对 WAN 2.1 固定按 40 显示。
- 未命中任何前缀的 LoRA 键按 1.0 处理（满权重加载），不会静默丢层。

## 五、预设

- 点 `REC` 进入保存模式（按钮变红），再点下方 1~8 中任一数字，把当前曲线存到该槽位。
- 直接点数字即载入对应槽位的曲线。
- 预设保存在 `ComfyUI/user/element_easy/presets/Load_Lora_Curve_presets.json`，与 Model Merge (Curve) 的 8 个槽位互相独立。

## 六、注意

- 曲线数据损坏或无效时按平线 1.0 处理（满权重加载），不会误把后段权重清零。
- `strength_model = 0` 时直接返回原模型（与标准 Load LoRA 一致）；负值会对 LoRA 增量反向缩放。
- LoRA 格式支持与 ComfyUI 原生 LoraLoaderModelOnly 相同（kohya / diffusers 等由 ComfyUI 原生映射处理）。
- 施加方式为 `add_patches`，每层强度写入 patch 的 strength，可与原生 Load LoRA、Model Merge (Curve) 任意串联。
- `model_type` 与实际模型不符时，可能没有任何前缀命中，此时 LoRA 会按满权重加载（控制台会输出 `施加 x/y 键` 与分组数，可据此核对）。