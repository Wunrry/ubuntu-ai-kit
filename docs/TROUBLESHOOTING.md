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

## Isaac Sim 5.1 启动后段错误（R595）

在 Ubuntu 24.04 的一台 RTX 5070 Ti 笔记本上，`595.99.02` 驱动通过预检，Isaac Sim 5.1.0 在 `app ready` 后于 `librtx.scenedb.plugin.so` 崩溃，脚本退出码为 **139**（段错误）。切换到 R580 后用户确认崩溃消失。该次日志无显存耗尽报错；两台笔记本都有 12 GB 显存。对于相同症状，优先复测 `580-open`，其余 Isaac Sim 环境先保持原样，以隔离驱动变量。[NVIDIA 的同类 R595 问题记录](https://github.com/isaac-sim/IsaacSim/issues/646)也建议使用 R580。

先检查当前驱动、Ubuntu 仓库的候选版本和 APT 将要执行的操作：

```bash
nvidia-smi --query-gpu=name,driver_version --format=csv
apt-cache policy nvidia-driver-580-open
apt-get -s install nvidia-driver-580-open
```

确认有可用候选版本，且模拟输出符合预期的驱动及依赖变更后，从工具包目录运行 `bash scripts/install-driver.sh`。该脚本为 RTX 50 系列安装当前候选的 `nvidia-driver-580-open` 补丁版本；候选缺失或是转往其他分支的过渡包时，脚本会停止。保存工作并重启；如果 Secure Boot 提示注册 MOK，按下节操作。重新登录后验证实际加载的驱动，再复测仿真：

```bash
cd ~/ubuntu-ai-kit
bash scripts/test-driver.sh
PYTHONUNBUFFERED=1 bash scripts/test-isaacsim.sh
```

确认驱动版本为 `580.x`，并检查这次生成的 `results/isaacsim.json`（相对于工具包数据目录）是否包含 `"status": "passed"`。`app ready` 和硬件预检通过都只是启动阶段的信号。如果 APT 没有候选版本、模拟输出涉及其他系统软件，或重启后仍加载 R595，请先核对驱动安装来源和软件源，再决定切换方案。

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

## 自动挂起导致下载中断

`install` 子命令使用 systemd 的临时锁阻止自动挂起。只读检查、测试和程序启动不会申请该锁。安装退出后锁会释放，Ubuntu 继续使用原来的电源设置。若系统无法获取锁，脚本会提示并继续安装。

笔记本请保持开盖并接通电源。合盖可以触发独立的挂起策略，临时锁不保证拦截合盖动作。屏幕熄灭和锁屏仍由桌面设置控制，不等同于系统挂起。

如果日志提示防休眠未启用，或准备运行会下载模型的首次测试，可打开 Ubuntu「设置 → 电源 → 自动挂起」，关闭当前电源模式的自动挂起；笔记本通常分别设有「使用电池」和「接通电源」两项。完成下载后可恢复原设置。

如果已经在系统设置里处理了自动挂起，可以显式跳过临时锁：

```bash
AI_KIT_KEEP_AWAKE=0 bash scripts/install-all.sh
```

## 下载超时与并发设置

工具包默认给 uv 设定 300 秒 HTTP 读取超时、30 秒连接超时和 10 次 HTTP 重试。读取超时限制的是两次读取之间的等待时间；工具包没有用它限制单个大文件的下载总时长。uv 会以读取超时和连接超时中较小的值作为连接超时。

CUDA 和 Isaac Sim 的安装默认同时下载 2 个文件，以限制大型 wheel 的并发传输。CPU 环境使用短 HTTP 探测检查 PyPI 和 PyTorch CPU 索引：每个请求最多 4 秒，两处首次响应时间都在 1 秒以内才把并发提高到 4，否则保持 2。索引探测不测大文件吞吐；探测失败时安装仍会继续。uv 程序本身由 pip 安装，默认使用 60 秒超时和 5 次重试。

如果 CPU 环境依然超时，可显式设为 2 路并发。已导出的四个 `UV_*` 变量也可以逐项覆盖默认设置。日志会显示所用参数；脚本不会修改 `~/.bashrc` 或系统网络配置。

```bash
UV_CONCURRENT_DOWNLOADS=2 bash scripts/install-all.sh --device cpu
```

这些 `UV_*` 设置用于 uv 下载 Python 和 Python 包。Ubuntu 软件包由 apt 下载，测试模型也使用各自的下载器；请根据日志里实际报错的命令定位下载失败。

## 下载失败或中断

在相同目录重跑安装或测试命令。已完整下载并通过 SHA-256 校验的样例、YOLO 权重和 Ollama 安装包会复用。未完成的 `.part` 文件会重新下载。Python 包复用 uv 缓存。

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
