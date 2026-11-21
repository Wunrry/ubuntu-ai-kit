# Ubuntu AI Kit：从装好 Ubuntu 到 AI 软件可用

本教程从 **Ubuntu 已经安装完成、能够进入桌面并联网** 开始。Ubuntu 安装本身由你的另一份教程负责。目标系统为 **Ubuntu 24.04 LTS / x86_64**。

本套工具包含 Whisper、麦克风连续语音识别、Ollama、Ultralytics YOLO 和可选 Isaac Sim。每个组件有独立安装、测试入口，也可以一键安装常用组件。默认使用命令行和 Python，模型在本地推理，首次安装和模型下载需要联网。

## 1. 三台机器采用什么方案

| 机器 | Whisper / 实时识别 / YOLO | Ollama | Isaac Sim 5.1.0 |
|---|---|---|---|
| 本机：双路 Xeon，128 GB 内存，Quadro K620 | CPU 环境，实际推理验证 | CPU，小模型验证 | 无 RT 核心，无法运行；仅交付脚本 |
| 两台 RTX 5070 Ti 笔记本 | CUDA 13.0 + PyTorch 2.14.1 | 自动 GPU 加速，并检测实际显存加载 | 12 GB 显存低于官方 16 GB 最低规格；已在 R580 驱动上验证无窗口启动 |

RTX 50 系列使用 Blackwell 架构，不能照搬旧显卡的 CUDA/PyTorch 环境。脚本为 CPU 与 CUDA 分别提供完整的依赖锁文件，并在测试时实际执行推理。GPU 环境运行失败不会被记为 CPU 测试通过。

## 2. 获取工具包

从 [GitHub 仓库](https://github.com/Wunrry/ubuntu-ai-kit) 获取工具包。新装 Ubuntu 若没有 `git`，先安装它：

```bash
sudo apt-get update
sudo apt-get install -y git
```

```bash
cd ~
git clone https://github.com/Wunrry/ubuntu-ai-kit.git
cd ubuntu-ai-kit
bash kit.sh --help
```

如需复刻已验证的版本，请使用对应的 Git 标签或 Release。选择压缩包时，把 `ubuntu-ai-kit.tar.gz` 和 `ubuntu-ai-kit.tar.gz.sha256` 下载到用户主目录，再校验并解压：

```bash
cd ~
sha256sum -c ubuntu-ai-kit.tar.gz.sha256
tar -xzf ubuntu-ai-kit.tar.gz
cd ubuntu-ai-kit
bash kit.sh --help
```

也可以直接复制整个文件夹。请保持目录结构完整，入口脚本需要调用上一级的 `kit.sh`。教程统一通过 `bash` 调用脚本，文件复制后即使丢失执行权限也无需执行 `chmod`。如需自定义数据目录，请在首次安装前完成[数据目录配置](#11-日志结果与复刻边界)。

**请以普通用户运行脚本。** 安装脚本会在开始时请求 sudo 密码，终端输入不回显；安装期间自动续期认证，结束后停止续期。密码不会写进配置、日志或教程。

安装脚本会在取得 sudo 权限后临时阻止自动挂起，并在退出时解除。笔记本请接通电源、保持开盖；首次测试也会下载模型，可在 Ubuntu「设置 → 电源」暂时关闭自动挂起。若脚本提示防休眠未启用，请按[自动挂起排查](docs/TROUBLESHOOTING.md#自动挂起导致下载中断)操作。

本机虽然已经手动安装 `curl`，但新机器不能假定存在它。基础安装脚本会通过 Ubuntu 自带的 `apt-get` 安装 `curl`、CA 证书、Git、Python 虚拟环境、FFmpeg 和 PortAudio 等依赖，无须预先使用 curl 下载脚本。

## 3. RTX 5070 Ti 笔记本：先安装驱动，再一键安装

先接通电源，在终端执行：

```bash
cd ~/ubuntu-ai-kit
bash scripts/install-driver.sh
```

RTX 50 系列默认安装 Ubuntu 仓库中的 `nvidia-driver-580-open`。脚本选择仓库当前可用的 R580 补丁版本；没有真实 R580 候选包时会停止安装。该软件包提供 NVIDIA 开源内核模块，与 nouveau 驱动独立。Whisper 和 YOLO 的 CUDA 13.0 环境要求 NVIDIA 驱动至少为 `580.65.06`，安装时会验证版本并运行一次 GPU 矩阵运算。其他 NVIDIA 显卡使用 `ubuntu-drivers install` 按硬件推荐处理。

**在 RTX 5070 Ti 笔记本上安装 Isaac Sim 5.1.0 时，优先使用 `580-open`。** 实测 `595.99.02` 在 RTX 渲染器启动阶段崩溃（退出码 139），切换到 R580 后恢复。预检发现 RTX 50 系列使用其他驱动分支时会发出警告。已装 R595 的机器见[驱动切换与复测](docs/TROUBLESHOOTING.md#isaac-sim-51-启动后段错误r595)。

驱动安装后保存工作，手动重启：

```bash
sudo reboot
```

如果 Secure Boot 开启，安装或重启可能要求设置并注册 MOK。按提示在重启画面选择 `Enroll MOK`，完成后再次启动 Ubuntu；这一步需要实际操作，不能由 Bash 代替。详见 [驱动与故障排查](docs/TROUBLESHOOTING.md)。

重新打开终端：

```bash
cd ~/ubuntu-ai-kit
bash scripts/test-driver.sh
bash scripts/install-all.sh
bash scripts/test-all.sh
```

`install all` 一次请求 sudo 认证，安装基础依赖、Whisper（包含实时识别依赖）、Ollama 和 YOLO。`test all` 下载语音样例、Whisper tiny 模型和 YOLO11n 权重，使用随包附带的 YOLO 图片执行检测，并汇总推理结果。**驱动和 Isaac Sim 使用独立入口**，因为前者需要重启，后者有单独的硬件和许可条件。

Python 依赖下载会自动设置 uv 的超时、重试和并发，安装日志会列出所用值。已导出的 `UV_*` 网络参数优先，详见[下载超时与并发设置](docs/TROUBLESHOOTING.md#下载超时与并发设置)。

## 4. 本机 K620：验证 CPU 环境

```bash
cd ~/ubuntu-ai-kit
bash scripts/install-all.sh --device cpu
bash scripts/test-all.sh --device cpu
```

K620 在 `auto` 模式下也使用 CPU。其他未能读取驱动信息的 NVIDIA 显卡会要求先安装驱动，或显式选择 `--device cpu`。CPU 测试验证软件推理；驱动状态由 `bash scripts/test-driver.sh` 单独验证。交付时的具体状态见 [本机验证报告](docs/VALIDATION.md)。

## 5. 每个软件的一键入口

从项目根目录运行 `bash scripts/脚本名.sh`。例如，`bash scripts/install-whisper.sh` 等价于总入口命令 `bash kit.sh install whisper`。

| 组件 | 安装脚本 | 测试脚本 | 测试检查什么 |
|---|---|---|---|
| 基础环境 | `scripts/install-base.sh` | `scripts/test-base.sh` | 命令、Python venv、音频依赖 |
| NVIDIA 驱动 | `scripts/install-driver.sh` | `scripts/test-driver.sh` | `nvidia-smi`、GPU 信息 |
| Whisper | `scripts/install-whisper.sh` | `scripts/test-whisper.sh` | 实际转写，检查已知语音内容 |
| 实时识别 | `scripts/install-realtime.sh` | `scripts/test-realtime.sh` | 文件驱动的分句和推理，不开启麦克风 |
| 麦克风 | 随实时识别安装 | `scripts/test-microphone.sh` | 录音 3 秒，检查输入设备和音频信号 |
| Ollama | `scripts/install-ollama.sh` | `scripts/test-ollama.sh` | 服务版本、模型、问答、实际 CPU/GPU 加载 |
| YOLO | `scripts/install-yolo.sh` | `scripts/test-yolo.sh` | 在内置图片中检测 `person`，保存标注图 |
| Isaac Sim | `scripts/install-isaacsim.sh` | `scripts/test-isaacsim.sh` | 硬件预检、启动、方块落到地面的物理测试 |
| 常用软件合集 | `scripts/install-all.sh` | `scripts/test-all.sh` | 基础环境 + 前四项常用 AI 功能 |

所有安装脚本都能再次执行：基础依赖按需补齐；Python 环境同步到锁定版本；下载文件经过哈希校验；Ollama 服务只管理本工具包创建的实例。CPU/CUDA 环境切换需要先备份原环境，详见故障排查。

## 6. Whisper：音频文件转文字

```bash
bash scripts/test-whisper.sh
mkdir -p ~/transcripts
bash scripts/start-whisper.sh ~/Downloads/录音.wav \
  --language zh --task transcribe --output_dir ~/transcripts
```

默认模型为多语言 `tiny`，用于降低首次下载量并验证流程。中文也可以使用 `base` 或 `small`，通常准确度更高，但耗时和资源占用也增加：

```bash
bash scripts/start-whisper.sh ~/Downloads/录音.wav \
  --model small --language zh --fp16 False --output_dir ~/transcripts
```

CPU 使用 `--fp16 False`；笔记本 GPU 可省略这个参数。文件测试使用 Whisper 官方已知英文样例，检查内容；它不能替代你的实际中文录音质量评估。

## 7. 实时语音识别：麦克风 → 中文文字

```bash
bash scripts/install-realtime.sh
bash scripts/test-realtime.sh
bash scripts/start-realtime.sh --list-devices
bash scripts/test-microphone.sh
bash scripts/start-realtime.sh --language zh
```

测试麦克风时请说话。最后一条命令开始连续监听；默认停顿 0.6 秒或连续说话满 6 秒后识别一段。按 **Ctrl+C** 结束。转写文字会追加到数据目录下的 `results/realtime-时间.jsonl`，默认不保存原始录音。

这属于**分句连续识别**：采用简单能量阈值判断停顿，再用 Whisper 推理，并非逐字即时输出。低延迟、中文准确度、环境噪声需要根据实际设备调整。

```bash
# 使用编号为 2 的麦克风；编号来自 --list-devices
bash scripts/start-realtime.sh --input-device 2 --language zh

# GPU 笔记本可以尝试准确度更高的 small 模型
bash scripts/start-realtime.sh --model small --device cuda --language zh

# 环境噪声大时提高阈值；希望更快出字时缩短最长分段
bash scripts/start-realtime.sh --energy 0.015 --silence 0.5 --max-seconds 4
```

单独检查指定麦克风：

```bash
bash scripts/start-realtime.sh --input-device 2 --check-microphone
```

录音接口可打开但未检测到明显音频时，麦克风检查返回 77。先检查 Ubuntu“设置 → 声音 → 输入”、静音键和设备选择。

## 8. Ollama：本地模型问答

安装脚本将 `/usr/local/bin/ollama` 链接到 `/opt/ubuntu-ai-kit/ollama/<版本>/bin/ollama`。如果当前终端的 `PATH` 不包含 `/usr/local/bin`，请使用 `/usr/local/bin/ollama` 代替下方示例中的 `ollama`。

```bash
bash scripts/test-ollama.sh
ollama run qwen2.5:0.5b
```

默认模型约数百 MB，适合 CPU 冒烟测试。RTX 5070 Ti 笔记本可以另行尝试更大模型，例如：

```bash
ollama pull qwen2.5:7b
ollama run qwen2.5:7b
ollama ps
```

模型大小、量化和上下文长度都会影响显存占用；实际能否完全放入 GPU 以 `ollama ps` 为准。内置一键测试仍使用固定默认模型。

Ollama 的 systemd 服务随系统启动，监听 `127.0.0.1:11434`，将模型存放在 `/var/lib/ollama/models`。查看或停止服务：

```bash
systemctl status ollama
journalctl -u ollama -n 80 --no-pager
sudo systemctl stop ollama
```

## 9. YOLO：图片与摄像头目标检测

```bash
bash scripts/test-yolo.sh
```

测试读取随包提供的 [NASA 宇航员照片](tests/fixtures/README.md)，要求检出至少一个置信度不低于 0.5 的 `person`，并将标注图写入数据目录下的 `results/yolo/astronaut-detected.jpg`。首次测试会下载下方示例也使用的 `yolo11n.pt` 权重。

检测自己的图片：

```bash
bash scripts/start-yolo.sh predict \
  model="${AI_KIT_HOME:-$HOME/.local/share/ubuntu-ai-kit}/models/yolo11n.pt" \
  source="$HOME/Pictures/test.jpg" device=cpu save=True
```

GPU 笔记本将 `device=cpu` 改为 `device=0`。在有摄像头、桌面会话可用的机器上，还可以尝试 `source=0 show=True`；摄像头测试未包含在自动测试中。

## 10. Isaac Sim：可选，先检查再安装

```bash
bash scripts/check-isaacsim.sh
```

本项目使用 **Isaac Sim 5.1.0 + 独立 Python 3.11**。[NVIDIA 最低规格](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/requirements.html#system-requirements)列出 16 GB 显存，并指出低显存主要影响复杂场景和多传感器工作负载。12 GB 的 RTX 5070 Ti 笔记本可在预检警告后继续安装；运行结果请以本机测试为准。缺少光线追踪核心（RT Cores）的 K620 仍被预检拦截。

```bash
bash scripts/install-isaacsim.sh
bash scripts/start-isaacsim.sh isaacsim.exp.compatibility_check
bash scripts/test-isaacsim.sh
bash scripts/start-isaacsim.sh
```

建议先在 Compatibility Checker 中运行 **Test Kit**，再执行基础场景测试。首次验证时先退出其他占用显存的推理程序，并用 `nvidia-smi` 观察显存占用。基础场景测试的通过结果只适用于该场景。

首次导入或启动时，请按 NVIDIA 的提示阅读并决定是否接受许可。首次安装和启动需要下载大量包、扩展与资源，建议预留至少 100 GB 空间。

[Isaac Sim 安装说明](docs/ISAAC_SIM.md)包含驱动选择、基础场景测试和目标机器验证记录。

## 11. 日志、结果与复刻边界

默认工作数据目录：`~/.local/share/ubuntu-ai-kit/`。

```text
envs/       每个软件的 Python 虚拟环境
tools/      本工具包使用的 uv
models/     Whisper 与 YOLO 模型
cache/      可复用下载及 Python 缓存
logs/       每次安装和测试的日志
results/    JSON 结果、YOLO 标注图、实时转写和测试汇总
locks/      本机实际使用的依赖锁文件
state/      安装状态和运行配置
```

如需自定义数据目录，请在首次安装前打开 `~/.bashrc`，添加或更新以下一行。示例使用主目录下的 `ai-data`；也可以替换为其他绝对路径。

```bash
export AI_KIT_HOME="$HOME/ai-data"
```

保存后，在当前 Bash 终端运行 `source ~/.bashrc`。此后新开的交互式 Bash 终端也会读取同一设置。直接在终端输入 `export` 只影响当前会话及其子进程。安装、测试和启动时应使用同一路径；修改变量不会迁移已有环境，改用新目录后需要重新安装到该目录。

`AI_KIT_HOME` 不改变 Ollama 的 systemd 服务配置。该服务的模型仍存放在 `/var/lib/ollama/models`。

Python 主程序及其传递依赖采用锁文件和 SHA-256 校验；Ubuntu 系统包使用当时配置的软件仓库安全更新，无法承诺跨时间获得完全相同的内核和驱动。Ollama 的模型标签也可能更新，测试报告会记录模型 digest。Isaac Sim 固定应用版本并保存实际依赖清单，传递依赖未完整锁定。

`test all` 的汇总保存在 `results/summary.tsv`：PASS 为通过，FAIL 为失败，SKIP 为条件不足。文件分句识别通过与麦克风录音通过分别记录。驱动和 Isaac Sim 不在常用软件汇总中，请单独验证。

## 12. 参考与维护

- [本机验证报告](docs/VALIDATION.md)
- [故障排查](docs/TROUBLESHOOTING.md)
- [软件来源与版本选择](docs/SOURCES.md)
- [Isaac Sim 安装说明](docs/ISAAC_SIM.md)
- [GitHub 发布检查与打包](docs/PUBLISHING.md)
- 版本配置：`config/versions.env`；Python 直接依赖：`config/*.in`。
- 维护者修改依赖后运行 `bash scripts/update-locks.sh`，再在 CPU 和实际 GPU 上重新测试。仅改版本配置不会自动重写锁文件。

本项目的脚本和文档采用 [MIT 许可证](LICENSE)。第三方软件、模型和[测试照片](tests/fixtures/README.md)各自适用上游条款；分发、商用或训练前请核对相应许可，尤其是 Ultralytics 与 NVIDIA 组件。
