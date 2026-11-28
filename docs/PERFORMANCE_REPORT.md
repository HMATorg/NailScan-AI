# Performance Benchmark Report

Measured on the local development host (Windows, CPU-only, Python 3.13.12, PyTorch 2.14.1, `timm 1.0.31`) using [benchmark_inference.py](file:///d:/NailScan-AI/scripts/benchmark_inference.py) across 10 consecutive runs on `640×480` RGB JPEG images with the real `densenet201` champion weights (`18,104,454` parameters).

## Measured CPU Latency Results

| Pipeline Stage | Runs | p50 (ms) | p95 (ms) | p99 (ms) | Mean (ms) |
|---|---:|---:|---:|---:|---:|
| Image Quality Assessment (OpenCV/PIL) | 10 | **10.1** | 14.7 | 16.9 | 10.9 |
| DenseNet-201 Inference + Temp Scaling | 10 | **170.7** | 228.2 | 255.2 | 178.5 |
| Grad-CAM (`features.norm5`) + Unpadding | 10 | **742.1** | 906.8 | 946.8 | 774.6 |
| **Combined End-to-End AI Pipeline** | 10 | **~923** | **~1,150** | **~1,219** | **~964** |

## Concurrency & Resource Controls
- Inference bounded by `INFERENCE_MAX_CONCURRENCY=2` (`asyncio.Semaphore`).
- Grad-CAM bounded by `GRADCAM_MAX_CONCURRENCY=1` (`asyncio.Semaphore`) to prevent memory spikes.
- Model initialized once per process with warm-up forward pass at startup.
- GPU benchmarking was not executed on this host because no NVIDIA GPU (`nvidia-smi`) is present; CUDA acceleration is supported via `INFERENCE_DEVICE=cuda` and `docker-compose.gpu.yml`.
