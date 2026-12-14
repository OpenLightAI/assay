# OpenLight Model Checkpoints (`model/checkpoints`)

This folder stores model weights and exported runtime graphs for `OpenLightAssayNet`.

## Supported Formats

1. **PyTorch State Dictionaries (`.pt` / `.pth`):**
   - e.g., `openlight_assay_net_v3_epoch15.pt`
   - Contains model parameters (`state_dict`), optimizer states, and training step metadata.
   - Loaded via:
     ```python
     import torch
     from model import OpenLightAssayNet
     
     model = OpenLightAssayNet()
     model.load_state_dict(torch.load("model/checkpoints/best_weights.pt", map_location="cpu"))
     model.eval()
     ```

2. **ONNX Graphs (`.onnx`):**
   - e.g., `openlight_assay_net_quantized.onnx`
   - Exported for low-latency (<50ms) inference in microservice sidecars without requiring a heavy PyTorch GPU environment.

3. **Calibration & Temperature Scaling Parameters (`calibration.json`):**
   - Contains Platt scaling or Temperature Scaling constants ($T$) to ensure the calibrated confidence score $c \in [0.0, 1.0]$ matches true empirical accuracy before escalating to human reviewers.
