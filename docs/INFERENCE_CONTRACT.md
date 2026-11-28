# NailScan-AI Inference Contract

Authoritative machine-readable contract: [inference_contract.json](file:///d:/NailScan-AI/packages/api-contracts/inference_contract.json)

## 1. Model Identity & Checksum
- **Architecture:** `densenet201` via `timm.create_model("densenet201", pretrained=False, num_classes=6)`
- **Checkpoint:** `artifacts/models/champion_cnn.pth`
- **SHA-256:** `c01a95cdd0f1a6431734e33dcd5f3f284dc0536ec0ec0a65b38440c13e33a46a`
- **Strict Loading:** `model.load_state_dict(state_dict, strict=True)` with `weights_only=True`
- **Evaluation Mode:** `model.eval()` for all inference.

## 2. Exact Preprocessing Pipeline (Frozen)
1. **EXIF Orientation:** Apply `PIL.ImageOps.exif_transpose(image)`.
2. **Color Space:** Convert to 3-channel `"RGB"`.
3. **Aspect-Ratio Preserving Square Pad (`square_pad_128_bicubic`):**
   - Given `(width, height)`, let `side = max(width, height)`.
   - Create a square RGB canvas of size `(side, side)` filled with `(128, 128, 128)`.
   - Paste original image centered at `((side - width) // 2, (side - height) // 2)`.
   - Resize canvas to `(224, 224)` using `PIL.Image.Resampling.BICUBIC`.
   - Record `(orig_w, orig_h, side, pad_left, pad_top)` for exact Grad-CAM unpadding/alignment.
4. **Tensor Conversion & Normalization:**
   - Convert to `float32` tensor in `[0.0, 1.0]` with shape `(1, 3, 224, 224)`.
   - Normalize channel-wise using ImageNet statistics:
     - `mean = [0.485, 0.456, 0.406]`
     - `std = [0.229, 0.224, 0.225]`

## 3. Postprocessing, Calibration & Abstention
1. Compute raw logits `z = model(x)` under `torch.inference_mode()`.
2. Apply temperature scaling: `scaled_logits = z / T`, where `T = 1.6901872158050537`.
3. Apply softmax **once**: `probs = torch.softmax(scaled_logits, dim=-1)`.
4. Verify `abs(sum(probs) - 1.0) < 1e-4`.
5. Sort descending to produce ranked `top_k` predictions mapped via `idx_to_class`.
6. Evaluate abstention threshold `tau = 0.4505201280117035`:
   - If `max(probs) < tau` or `abstain_all == True`: outcome = `UNCERTAIN_PREDICTION`.
   - Else: outcome = `PREDICTION_AVAILABLE`.

## 4. Grad-CAM Contract
- Must run in a **separate gradient-enabled context** (`torch.enable_grad()`), never reusing tensors from `torch.inference_mode()`.
- Target layers by architecture:
  - `densenet201`: `features.norm5` (applying ReLU after `norm5` matching DenseNet forward pass)
  - `resnet50`: `layer4`
  - `efficientnetv2_s`: `conv_head`
- Unpad the `224x224` Grad-CAM heatmap back to the exact unpadded region of the original image dimensions `(orig_w, orig_h)` before overlaying.
- On Grad-CAM failure, preserve the valid classification result and record explanation status `FAILED`.
