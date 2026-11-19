# Isaac Sim 5.1.0 安装与验证说明

本分支为可选项。在制作本工具包的 K620 主机上，没有安装、启动或运行测试 Isaac Sim；不能据此声称在 RTX 5070 Ti 笔记本上验证通过。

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

预检检查 RTX GPU、显存、驱动和系统内存。默认要求驱动不低于 580.65.06，并具备约 16 GB 显存和约 32 GB 系统内存。工具包数据目录所在文件系统可用空间低于 50 GiB 时阻止安装，建议预留 100 GB 以上。若主目录所在文件系统低于 50 GiB，预检会发出警告；请核对扩展和缓存的实际位置与可用空间。安装脚本在请求 sudo 认证前执行此预检。

12 GB 的 RTX 5070 Ti 笔记本不满足官方显存最低要求，可以显式使用 `--experimental` 放宽显存阈值。实验模式仍然检查 RTX、驱动、内存和磁盘；它不能让无 RT 核心的 K620 运行 Isaac Sim。

检查结果会记录为 `blocked`、`experimental` 或 `preflight_passed`；后两者不等于运行通过。预检退出码 77 表示条件不足。

## 笔记本实验流程

```bash
cd ~/ubuntu-ai-kit
bash scripts/test-driver.sh
bash scripts/check-isaacsim.sh --experimental
bash scripts/install-isaacsim.sh --experimental
bash scripts/start-isaacsim.sh --experimental isaacsim.exp.compatibility_check
bash scripts/test-isaacsim.sh --experimental
bash scripts/start-isaacsim.sh --experimental
```

标准支持范围内的 RTX 设备省略 `--experimental` 即可。

首次启动，由 NVIDIA 提示接受 Omniverse 许可。请阅读许可并自行回答。脚本不预设 `OMNI_KIT_ACCEPT_EULA`，不代替使用者接受条款。

自动场景测试在无窗口模式下创建地面和动态方块，执行 120 个带渲染的物理步，检查方块是否从约 2 米处下落并停在地面附近，结果保存为 `results/isaacsim.json`。无窗口模式仍要求 RTX、Vulkan 和可用驱动。

## 完成目标机器验证时应该记录什么

记录实际 GPU 名称、显存、系统内存、驱动、`check-isaacsim.sh` 结果、官方 Compatibility Checker 结果、场景测试 JSON，以及能否打开图形界面。

12 GB 设备运行基础场景成功，也只能说明该小场景在当时环境下可运行，不改变官方最低要求。多摄像头、RTX 传感器、大场景或 Isaac Lab 训练需要另行验证。本工具包不包含 Isaac Lab 和 ROS 2 的安装。

## 依赖复刻的限制

Whisper/YOLO 使用完整哈希锁文件。Isaac Sim 分支固定主版本，安装时会保存 `locks/isaacsim-installed.txt`，但未在此机器上解析、下载及验证所有 NVIDIA 依赖，所以没有把它标成完整锁定、可直接保证复刻的环境。

如需正式部署，应在符合要求的目标 RTX 机器上完成安装和运行验证，再保存相关 NVIDIA 包、扩展缓存与精确版本清单，并遵守各自分发许可。

## 官方参考

- https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_python.html
- https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/requirements.html
- https://docs.omniverse.nvidia.com/dev-guide/latest/linux-troubleshooting.html
