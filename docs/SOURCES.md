# 软件来源与版本选择

资料和包版本于本机制作期间查询。版本固定以 `config/versions.env` 和 `locks/` 中的实际锁文件为准，官方最新版本以后可能变化。

| 组件 | 版本 | 选择原因与来源 |
|---|---|---|
| Ubuntu | 24.04 LTS x86_64 | 三台机器统一系统系列；实际内核和安全更新随 apt 仓库变化 |
| uv | 0.13.8 | 隔离环境与哈希锁文件安装；https://docs.astral.sh/uv/ |
| PyTorch | 2.14.1+cpu / 2.14.1+cu130 | 同时提供 Python 3.12 的 CPU 与 CUDA 13.0 wheel；[CPU 仓库](https://download.pytorch.org/whl/cpu/torch/)、[CUDA 13.0 仓库](https://download.pytorch.org/whl/cu130/torch/) |
| torchvision | 0.29.1，对应 CPU/cu130 | 支持 PyTorch 2.14.1；[CPU 仓库](https://download.pytorch.org/whl/cpu/torchvision/)、[CUDA 13.0 仓库](https://download.pytorch.org/whl/cu130/torchvision/) |
| OpenAI Whisper | 20250625 | 官方 Python 实现；https://github.com/openai/whisper |
| sounddevice | 0.5.2 | PortAudio 麦克风输入；https://python-sounddevice.readthedocs.io/ |
| Ollama | 0.40.16 | 制作时官方 release；固定 Linux amd64 包及 SHA-256；https://github.com/ollama/ollama/releases/tag/v0.40.16 |
| Ollama 模型 | qwen2.5:0.5b | 便于本机 CPU 测试；https://ollama.com/library/qwen2.5:0.5b |
| Ultralytics | 8.3.203 | 使用固定的 YOLO11 实现基线，通过 CPU 实际检测验证；https://github.com/ultralytics/ultralytics |
| YOLO 权重 | yolo11n.pt，assets v8.3.0 | nano 检测模型，固定下载 URL 和 SHA-256；https://github.com/ultralytics/assets/releases/tag/v8.3.0 |
| Isaac Sim | 5.1.0 | 固定有对应 Python 3.11 官方文档的版本；https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_python.html |

## 关键硬件判断依据

- RTX 5070 Ti **Laptop GPU** 的标准显存为 12 GB；桌面版规格不能套用到笔记本：https://www.nvidia.com/en-us/geforce/laptops/50-series/
- Isaac Sim 5.1.0 官方硬件表列出 16 GB 显存、32 GB 内存及 Linux 驱动 580.65.06，并说明需要 RT 核心、低显存会限制教程和工作流：https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/requirements.html
- NVIDIA 将 `580.65.06` 列为 CUDA 13.0 GA 对应的 Linux 驱动基线；PyTorch wheel 提供推理所需的 CUDA 运行库。参见 [CUDA 13.0 发布说明](https://docs.nvidia.com/cuda/archive/13.0.0/cuda-toolkit-release-notes/index.html)。
- Ollama Linux 安装和 systemd 服务说明：https://docs.ollama.com/linux

## 模型与测试数据校验

| 文件 | 来源 | SHA-256 |
|---|---|---|
| jfk.flac | OpenAI Whisper 官方 tests | `63a4b1e4c1dc655ac70961ffbf518acd249df237e5a0152faae9a4a836949715` |
| astronaut.png | [NASA 宇航员照片，经 scikit-image 分发](../tests/fixtures/README.md) | `88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5` |
| yolo11n.pt | Ultralytics assets v8.3.0 | `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1` |
| Ollama amd64 0.40.16 tar.zst | 官方 GitHub release | `87bfafb2acbc89b2e6a1be0a9043de6aa75fb450696f86bc426e65fc448f788d` |

Whisper 测试音频从固定的上游 Git 提交下载，YOLO 测试照片随包提供。两者均在测试时校验 SHA-256。Whisper 模型由官方下载器核对模型 URL 中的 SHA-256；Ollama 模型使用官方内容校验，测试 JSON 保存实际 digest。

## 维护注意事项

修改 `config/*.in`、`config/cpu.txt`、`config/cu130.txt` 后，运行 `bash scripts/update-locks.sh` 重新生成哈希锁文件，再在相应硬件上验证 CPU 和 CUDA 推理。

锁文件明确指定 PyTorch 的 `+cpu` 或 `+cu130` 版本。安装时从 PyPI 或 PyTorch 官方 wheel 仓库下载，并校验包哈希。

下载缓存与模型不直接包含在脚本压缩包中。首次安装需要联网；这份交付不是离线安装镜像。
