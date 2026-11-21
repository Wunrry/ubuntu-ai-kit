# Isaac Sim 5.1.0 安装与验证说明

在 Ubuntu 24.04 的 RTX 5070 Ti 笔记本上运行 Isaac Sim 5.1.0，优先使用 Ubuntu 仓库的 **`nvidia-driver-580-open`**。一台 12 GB 笔记本使用 `580.178.04` 完成无窗口启动；另一台使用 `595.99.02` 时在 `app ready` 后段错误，切换到 R580 后用户确认崩溃消失。若遇到相同症状，按[驱动切换与复测](TROUBLESHOOTING.md#isaac-sim-51-启动后段错误r595)操作。

该组件为可选项。K620 缺少光线追踪核心，不在本项目的 Isaac Sim 运行范围内。

## 版本与路径

使用 NVIDIA 5.1.0 官方 pip 安装方式：

```text
isaacsim[all,extscache]==5.1.0
额外索引：https://pypi.nvidia.com
Python：3.11（由 uv 单独下载，不替换 Ubuntu 3.12）
安装位置：工具包数据目录下的 envs/isaacsim
```

数据目录默认为 `~/.local/share/ubuntu-ai-kit`，可在首次安装前通过 [`AI_KIT_HOME`](../README.md#11-日志结果与复刻边界) 指定。

此选择是为明确教程的版本边界，不追随 `latest`。扩展和资源还可能在启动时下载。Ubuntu 24.04 的 glibc 满足此版本 pip 包要求。

## 本工具包预检

在 `ubuntu-ai-kit` 项目根目录运行：

```bash
bash scripts/check-isaacsim.sh
```

安装脚本在请求 sudo 认证前执行预检。预检检查 RTX 型号、驱动版本至少为 `580.65.06`、约 32 GB 系统内存及数据目录所在文件系统至少 50 GiB 可用空间。预检会对 RTX 50 系列上的非 R580 驱动发出兼容性警告。预检通过后仍需运行 Kit 和基础场景测试；驱动切换通过单独的安装脚本执行。建议预留 100 GB 以上。若主目录所在文件系统低于 50 GiB，预检会发出警告；请核对扩展和缓存的实际位置与可用空间。

[NVIDIA 的 5.1.0 最低规格](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/requirements.html#system-requirements)列出 16 GB 显存。其脚注指出，低于 16 GB 的显卡在渲染每帧超过 1,600 万像素的复杂场景时可能显存不足；正文还提醒部分教程、基准测试和多传感器工作负载受限。1,600 万像素是文档举出的负载条件，低于该像素数仍需实测显存占用。

12 GB 的 RTX 5070 Ti 笔记本会收到显存警告，可继续安装和验证。预检记录 `preflight_passed` 或 `preflight_passed_with_warnings` 时返回 0；`blocked` 时返回 77。两种通过状态均只表示可以继续安装。旧命令中的 `--experimental` 仍可使用，此参数已不再改变预检结果。

## 笔记本实验流程

```bash
cd ~/ubuntu-ai-kit
bash scripts/test-driver.sh
bash scripts/check-isaacsim.sh
bash scripts/install-isaacsim.sh
bash scripts/start-isaacsim.sh isaacsim.exp.compatibility_check
bash scripts/test-isaacsim.sh
bash scripts/start-isaacsim.sh
```

在 NVIDIA Compatibility Checker 窗口里点击 **Test Kit**，验证最小 Kit 应用能否启动。然后运行工具包的基础场景测试；通过后再打开图形界面并载入目标场景。

首次启动，由 NVIDIA 提示接受 Omniverse 许可。请阅读许可并自行回答。脚本不预设 `OMNI_KIT_ACCEPT_EULA`，不代替使用者接受条款。

自动场景测试以无窗口模式启动 Kit，选择实时光线追踪并关闭视口更新。测试创建地面和动态方块，执行 120 个物理步，检查方块是否从约 2 米处下落并停在地面附近。结果保存到数据目录下的 `results/isaacsim.json`。这个测试仍要求 RTX、可用驱动和 Vulkan，但不验证摄像头输出。

## 低显存笔记本验证

先单独运行 Isaac Sim。用 `ollama ps` 查看已加载模型，用 `ollama stop 模型名` 卸载占用显存的模型，并关闭运行中的 GPU 版 Whisper 或 YOLO。另一终端运行 `watch -n 1 nvidia-smi`，比较空闲、Kit 启动和载入场景时的显存占用。联调时可以把 Whisper 和 YOLO 改为 CPU，随后逐项加入需要的模型和传感器，并观察系统内存和显存。

从单个机器人和少量低分辨率传感器开始。在图形界面优先选用 RTX 实时渲染；在无窗口工作流中，仍需按需关闭视口更新和控制相机输出。无窗口模式可以保留离屏渲染，连接摄像头等传感器后需要重新测量。参见 [NVIDIA 性能优化指南](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/reference_material/sim_performance_optimization_handbook.html)。

## 目标机器验证记录

[两台 RTX 5070 Ti 笔记本的验证记录](VALIDATION.md#rtx-5070-ti-笔记本实测)区分了预检、无窗口启动和场景测试。复测时记录实际 GPU、驱动、预检状态、官方 Compatibility Checker 结果和本次场景测试的 JSON。图形界面和目标场景分别验证。

12 GB 设备运行基础场景成功，也只能说明该小场景在当时环境下可运行，不改变官方最低要求。多摄像头、RTX 传感器、大场景或 Isaac Lab 训练需要另行验证。本工具包不包含 Isaac Lab 和 ROS 2 的安装。

## 依赖复刻的限制

Whisper 和 YOLO 使用完整哈希锁文件。Isaac Sim 固定应用版本，安装时将实际依赖保存到 `locks/isaacsim-installed.txt`。传递依赖未完整锁定，复刻时需要核对驱动版本和应用测试结果。

如需正式部署，应在符合要求的目标 RTX 机器上完成安装和运行验证，再保存相关 NVIDIA 包、扩展缓存与精确版本清单，并遵守各自分发许可。

## 官方参考

- https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_python.html
- https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/requirements.html
- https://docs.omniverse.nvidia.com/dev-guide/latest/linux-troubleshooting.html
