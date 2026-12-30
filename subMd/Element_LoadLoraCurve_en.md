# Load Lora (Curve) Usage

Loads a LoRA and uses a depth curve to adjust how much LoRA each block receives.

**Category**: `Element_easy/lora`, output: `model` (MODEL)

---

## 1. Node and wiring

    model ──► Load Lora (Curve) ──► model
                lora_name = LoRA file
                strength_model = global strength
                model_type = matching family
                optional: Model Merge <family> Extras ──► extras

- **Load Lora (Curve)**: loads and applies the LoRA; the curve covers the main block stack. The output can go straight to a sampler or chain into other LoRA / merge nodes.
- **extras (optional)**: multipliers for non-block layers (e.g. Krea2 `txtfusion.*`, `first`, `last`). Reuses the `Model Merge <family> Extras` nodes; no extra connector node is needed.

## 2. Reading the curve

- X axis: normalized depth, 0 = closest to input, 1 = closest to output (blocks are laid out in the family's order).
- Y axis: **LoRA weight multiplier** for that block. `1.0` = full weight, `0` = no LoRA on that block, `0.5` = half weight.
- **Actual per-layer strength = strength_model × y**.
- Default is a flat 1.0 line, equivalent to a standard Load LoRA (full strength_model across all depths).
- The two dashed lines are references: horizontal y=0.5 and vertical x=0.5.
- The y=0.5 midline carries a tick for every block sample plus layer numbers (0-based, matching N in model keys `blocks.N`; for multi-segment families such as Auraflow / SDXL they are the sequential sampling order across segments): all numbers appear when the node is wide enough, otherwise they thin out automatically as 1→2→4→5→10… (evens first, then sparser); the last layer is added when it does not crowd the previous number.
- The preview box below the curve lists each block's actual weight as `strength_model × y` in real time (WAN 2.1 always previews 40 blocks).

**Controls**

| Action | Effect |
|---|---|
| Left-click empty area | Insert a point on the curve and start dragging it |
| Drag a point | Adjust the weight multiplier at that depth (end points only move in y) |
| Right-click a middle point | Delete that point |
| `Ctrl+Z` | Undo the last step |
| `curve` / `straight` | Switch between curve and linear mode |
| `reset` | Restore the default flat 1.0 line (full weight) |

## 3. Extras and non-block layers

Non-block layers have no depth order, so they are not on the curve; the Extras node sets their multipliers:

- Without `extras` connected, these layers all use 1.0 (full weight, same as a standard Load LoRA).
- Each slider is 0–1: `1.0` = full weight, `0` = no LoRA on that layer.
- When Extras is connected, `model_type` must be the same family; a mismatch raises an error.
- The same Extras node works for both Model Merge (Curve) and Load Lora (Curve); only the meaning of 1.0 differs (for Merge, 1.0 = model1 only).

## 4. Coverage per family

Identical to Model Merge (Curve):

| Family | Block stack driven by the curve | Extras node |
|---|---|---|
| Krea2 | `blocks` (up to 28) | Model Merge Krea2 Extras |
| MOSS Image | `layers` (up to 42) | Model Merge MOSS Image Extras |
| Qwen Image | `transformer_blocks` (up to 60) | Model Merge Qwen Image Extras |
| MiniMax H3 | `blocks` (up to 50) | Model Merge MiniMax H3 Extras |
| Auraflow | `double_layers` + `single_layers` | Model Merge Auraflow Extras |
| LTXV | `transformer_blocks` (up to 28) | Model Merge LTXV Extras |
| SDXL | `input_blocks` → `middle_block` → `output_blocks` | Model Merge SDXL Extras |
| WAN 2.1 | `blocks` (30 / 40 detected) | Model Merge WAN 2.1 Extras |

- Block counts are detected from the model's actual keys at runtime; WAN 2.1's 30/40 needs no manual choice. The preview box always shows 40 for WAN 2.1.
- LoRA keys that match no prefix are treated as 1.0 (full weight), so no layer is silently dropped.

## 5. Presets

- Click `REC` to enter save mode (the button turns red), then click a number 1–8 to save the current curve into that slot.
- Click a number directly to load that slot.
- Presets are stored in `ComfyUI/user/element_easy/presets/Load_Lora_Curve_presets.json`, independent from the 8 Model Merge (Curve) slots.

## 6. Notes

- If the curve data is corrupt or invalid, the node falls back to a flat 1.0 line (full weight) instead of clearing later layers.
- `strength_model = 0` returns the model untouched (same as a standard Load LoRA); a negative value reverses the LoRA delta scaling.
- Supported LoRA formats are the same as ComfyUI's native LoraLoaderModelOnly (kohya / diffusers etc. handled by ComfyUI's native mapping).
- Patches are applied via `add_patches`, with each layer's strength written into the patch strength, so it chains freely with native Load LoRA and Model Merge (Curve).
- If `model_type` does not match the actual model, no prefix may match and the LoRA loads at full weight; the console prints `施加 x/y 键` and the number of strength groups for verification.