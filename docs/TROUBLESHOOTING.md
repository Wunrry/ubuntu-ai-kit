# 驱动与常见故障

## 安装时输入 sudo 密码

从 `ubuntu-ai-kit` 项目根目录运行本文中的脚本。请以普通用户执行 `bash scripts/install-all.sh`。脚本在入口调用 `sudo -v`，随后每 25 秒刷新认证，直到脚本退出。输入时不会显示星号，直接输入密码并回车即可。

脚本不接受 `--password`，不将密码放进命令行、环境变量或文件。不要把密码写入要分发给他人的工具包。结束后如需立即清除系统的 sudo 缓存，可自行运行 `sudo -k`。

如果安装命令放在没有控制终端的自动化任务中，先在终端取得认证，或由你的自动化系统提供相应的权限机制。普通的一键安装建议直接在 Ubuntu 终端执行。

## NVIDIA 驱动不一致

典型错误：`Failed to initialize NVML: Driver/library version mismatch`。

```bash
bash scripts/doctor.sh
cat /proc/driver/nvidia/version
nvidia-smi
```

本机初始状态：内核已加载 535.288.01，用户态 NVML 链接指向 580.178.04，系统已安装新内核及 580 驱动并提示需要重启。旧 535 部分软件包属于升级遗留项，不能仅凭两个版本同时出现就断言安装损坏。

**先保存工作并重启，再检查。** 升级驱动后，当前内核中仍驻留旧模块，重启才能切换到磁盘上的新驱动。不要在桌面运行期间强行卸载正在使用的 NVIDIA 模块。

```bash
sudo reboot
# 重新登录后
cd ~/ubuntu-ai-kit
bash scripts/test-driver.sh
```

如果仍然失败，再运行 `bash scripts/install-driver.sh`，按 Ubuntu 推荐修复，并再次重启。不要把笔记本的 `580-open` 分支强装到 K620：Maxwell 旧卡不支持 NVIDIA open 内核模块。

本工具包没有自动重启机器，也没有在这台主机上删除旧驱动包。CPU 推理可以在驱动问题尚未解决时验证。

## RTX 5070 Ti 驱动或 CUDA 不可用

```bash
bash scripts/test-driver.sh
bash scripts/test-whisper.sh --device cuda
bash scripts/test-yolo.sh --device cuda
```

驱动安装后先重启。确认驱动为支持 RTX 50 的版本，GPU 处于可用状态。笔记本如处于 BIOS 的“仅集显”模式，需要选择支持独显的模式。

Whisper/YOLO 的 CUDA 环境包含 PyTorch 对应运行库；普通推理不要求额外安装整套系统 CUDA Toolkit，也不要求 `nvcc` 存在。`nvidia-smi` 显示的“CUDA Version”是驱动支持能力，不代表系统已安装相同版本的 CUDA Toolkit。

如果报 `no kernel image is available`，检查输出中的 PyTorch 版本、CUDA 运行时和 GPU 计算能力。工具包当前 CUDA 环境为 `cu130`，运行脚本会调用该虚拟环境的解释器。

## Secure Boot 与 MOK

```bash
mokutil --sb-state
```

Secure Boot 开启且驱动需要签名时，Ubuntu 安装过程可能要求设置一次性 MOK 密码。重启进入蓝色 MOK 管理页面后，选择 `Enroll MOK`，按提示确认并输入该一次性密码，再重新启动。

MOK 密码由你自行设置，与 sudo 密码可以不同。脚本不会绕过固件交互，也不会自动关闭 Secure Boot。

## 切换 CPU / CUDA 环境

切换 CPU/CUDA，或从旧版 `cu128` 迁移到 `cu130` 时，先退出该软件并备份旧环境，再重新安装。例如：

```bash
data_dir="${AI_KIT_HOME:-$HOME/.local/share/ubuntu-ai-kit}"
mv "$data_dir/envs/whisper" "$data_dir/envs/whisper.backup"
bash scripts/install-whisper.sh --device cuda
bash scripts/test-whisper.sh --device cuda
```

YOLO 同理。目录中的 Python venv 不建议复制到另一台机器直接运行，应复制脚本和锁文件重新安装。Ollama 可以通过再次执行其安装脚本切换设备设置；这会重启本工具包管理的 Ollama 服务。

## 麦克风没有声音或选错设备

```bash
bash scripts/start-realtime.sh --list-devices
bash scripts/start-realtime.sh --input-device 2 --check-microphone
bash scripts/start-realtime.sh --input-device 2 --language zh
```

先在 Ubuntu“设置 → 声音 → 输入”选择麦克风，观察音量条，确认硬件静音键关闭。台式机有音频输入接口不代表已经连接麦克风；接口可打开但录到全零时，脚本返回 77。

识别速度不足时使用 `tiny` 或 GPU。噪声触发误识别时提高 `--energy`，例如 `0.015`。说话被切断时增加 `--max-seconds`，例如 `10`；等待时间也会增加。固定最长段会切断连续句子，跨段内容可能有遗漏，当前实现不做逐字流式解码或字幕修订。

麦克风回调与推理解耦，音频队列最多保留约 10 秒；推理长期跟不上会提示丢块。请根据输出中的“推理秒数”和音频段时长评估设备性能。

## 下载失败或中断

在相同目录重跑安装/测试命令。已完整下载并通过 SHA-256 的样例、YOLO 权重和 Ollama 安装包会复用。未完成的 `.part` 文件会重新下载。Python 包复用 uv 缓存。

Whisper 官方模型下载器会核对模型 SHA-256；Ollama 的 pull 会验证内容摘要。不要用来源不明的权重替换本工具包模型。

工具包使用官方源，不自动修改系统代理或 apt 镜像。网络畅通不代表各站点永远可达；必要时按你自己的网络环境配置代理后重试。

## Ollama 问题

```bash
systemctl status ollama --no-pager
journalctl -u ollama -n 100 --no-pager
curl http://127.0.0.1:11434/api/version
ollama ps
```

如果 `ollama` 返回 `command not found`，先试用 `/usr/local/bin/ollama ps`。若绝对路径可用，请检查当前终端的 `PATH` 是否包含 `/usr/local/bin`。

工具包不会接管其他来源的 `ollama` 命令或 `ollama.service`。如已装过另一套，请先了解其模型和服务位置，备份后自行决定保留哪套安装。

GPU 安装会要求测试模型实际加载到显存。仅仅能访问 API 不算 GPU 验证通过。

## 测试返回码

- `0`：这项检查通过，具体覆盖范围以 JSON 中的 `scope` 为准。
- `77`：硬件或输入条件不足，例如 K620 的 Isaac Sim 预检、麦克风静音。
- 其他非零：安装、依赖、驱动或推理失败，请查看命令输出和日志。

`test all` 会继续运行其他常用软件测试并生成汇总。麦克风录音、驱动和 Isaac Sim 需要使用独立测试入口。
