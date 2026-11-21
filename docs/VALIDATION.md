# 本机验证报告

验证日期：2026-11-14（以测试机系统时间为准）。本报告仅描述实际完成的检查，不把目标笔记本的 GPU 环境视为已经实测。

## 测试机

- Ubuntu 24.04.5 LTS，x86_64，Python 3.12.3。
- 双路 Intel Xeon E5-2620 v4，共 32 线程；约 128 GB 内存。
- Quadro K620，AI 软件采用 CPU 路径。
- 测试前已有 `curl`；交付的基础安装脚本仍显式包含 curl 安装。

## 实际结果

| 项目 | 状态 | 证据和覆盖范围 |
|---|---|---|
| 基础环境 | 通过 | curl / Git / FFmpeg / uv / Python venv / PortAudio 等依赖存在 |
| Whisper | 通过，CPU | 官方约 11 秒语音样例被实际转写；检查 country、you 等已知内容；最终一次包含模型加载约 1.52 秒 |
| 实时识别分句流程 | 通过，CPU | 相同能量分句及推理路径读取已知音频，得到两段文字；分段会损失部分跨段词语 |
| 实时监听与退出 | 通过 | 默认输入流能打开，向进程组发送 Ctrl+C 后退出，退出码 130；没有残留监听进程 |
| 麦克风音频信号 | 条件不足 | 3 秒实际采集成功，但 RMS=0、peak=0；未验证真实说话或中文识别准确度 |
| Ollama | 通过，CPU | 0.40.16 服务运行；qwen2.5:0.5b 完成中文问答；API 确认显存加载为 0 |
| YOLO | 通过，CPU | 初版公交车样例检出 1 个 `bus`、4 个 `person`；当前样图的测试结果见下文 |
| 一键安装重复执行 | 通过 | 已安装环境上重跑 install all，随后 test all 返回 0；整次安装只输入 1 次 sudo 密码 |
| 连续单组件安装 | 通过 | 两次 install ollama 紧接执行并完成问答测试；修复了 sudo 续期子进程继承安装锁的问题 |
| CUDA 环境依赖 | 仅解析验证 | 当时使用 `cu128` 锁文件；安装计划检查成功，未运行 GPU 推理 |
| NVIDIA 驱动 | 尚未恢复验证 | 初始加载 535 驱动、用户态 NVML 为 580，存在待重启提示；未自动重启或删除旧驱动包 |
| Isaac Sim | 未安装、未运行 | 本机驱动预检失败，K620 也不具备所需 RT 核心；正常和实验模式均返回 77 |

模型冷启动、CPU 线程、缓存和系统负载都会影响耗时。上面的数字是一次实际运行值，不是性能承诺。CPU 语音样例测试也不代表麦克风实时中文识别的最终质量。

## 结果文件

工具包保留一份本次验证快照，便于离开测试机后核对：

- [测试汇总](validation/summary.tsv)
- [Whisper 结果](validation/whisper.json)
- [分句识别结果](validation/realtime.json)
- [实时监听与退出检查](validation/realtime-lifecycle.json)
- [麦克风检查](validation/microphone.json)
- [Ollama 结果及模型 digest](validation/ollama.json)
- [YOLO 当前样图的检测结果](validation/yolo.json)：CPU 实测检出 `person`，置信度 0.8989。测试同时记录模型预测的其他类别；通过条件只验证 `person`。
- YOLO 标注图由 `bash scripts/test-yolo.sh` 生成，位置为数据目录下的 `results/yolo/astronaut-detected.jpg`。发布包随附原始样图，标注图由用户本地生成。
- [其他检查汇总](validation/checks.json)

本机最新结果位于 `~/.local/share/ubuntu-ai-kit/results/`，安装与测试日志位于 `~/.local/share/ubuntu-ai-kit/logs/`。

## 脚本检查

- Bash 语法检查及 ShellCheck 通过。
- Python 脚本编译检查通过。
- Isaac Sim 预检回归测试覆盖 12 GB RTX 警告后继续、16 GB RTX 通过，以及 K620、旧驱动、内存或磁盘不足的拦截。回归测试使用模拟硬件输出。
- 安装脚本在独立伪终端下验证 sudo 密码输入，密码没有写入工具包文件或结果日志。

## 复制兼容性修复

`scripts/` 下原来的 23 个软链接入口已替换为普通 Bash 文件，按脚本自身位置查找上一级的 `kit.sh`，并显式使用 Bash 调用。整个工具包复制、改名或通过其他系统中转后，不再要求保留软链接；执行权限丢失时也可以使用 `bash scripts/install-all.sh` 等命令。仍需保留整个工具包的目录结构。

新增入口回归测试覆盖全部 23 个入口：复制到含中文和空格的路径、移除执行权限、从其他工作目录调用，并验证包含空格、空参数及字面特殊字符的参数完整传递。ShellCheck 和 Bash 语法检查通过。打包脚本会拒绝包含软链接入口的包。

## GitHub 发布前复测

发布前复测在 Ubuntu 26.04 主机上进行，使用独立的 Python 3.12 环境。PyTorch 升至 2.14.1 后，Whisper 和 YOLO 的 CPU 哈希锁实际安装成功；组件测试验证了样例下载、Whisper 文件转写、分句识别、YOLO 图片检测，以及现有 Ollama 服务的 CPU 问答。两套 `cu130` 锁文件通过安装计划检查，未执行 GPU 推理。Isaac Sim 预检和设备选择使用回归测试验证，未启动仿真。

`pip-audit` 本轮查询未在四份锁文件的 Python 包版本中报告已知漏洞。此结果仅覆盖查询时的漏洞数据库及锁定的 Python 包；Ubuntu 系统包、驱动、Ollama 二进制和 Isaac Sim 未纳入该项检查。

此前的 Ubuntu 24.04 安装结果见上表。发布前复测未在 Ubuntu 24.04 上重新执行 `install-all.sh`，也未重装系统驱动或 Ollama 服务。新笔记本仍需执行以下检查。

## RTX 5070 Ti 笔记本实测

两台笔记本的日志均报告 Ubuntu 24.04.4 LTS、RTX 5070 Ti Laptop GPU（12227 MiB）和 Isaac Sim 5.1.0。两台都收到低于 16 GB 的预检警告，仍进入 Kit 启动流程。

| 机器 | NVIDIA 驱动 | 结果 | 证据 |
|---|---|---|---|
| 第一台 | `580.178.04` | 无窗口启动完成 | 日志出现 `Simulation App Startup Complete`；未提供方块测试结果 JSON |
| 第二台，切换前 | `595.99.02` | 启动崩溃 | `app ready` 后出现 RTX 渲染器段错误（`librtx.scenedb.plugin.so`，退出码 139） |
| 第二台，切换后 | R580 | 启动崩溃消失 | 用户复测确认；未提供新驱动的具体版本号或场景测试结果 JSON |

这些记录支持在这套硬件上优先使用 R580。GUI、摄像头输出、机器人场景和联调负载的结果需分别记录。驱动检查和切换步骤见[故障排查](TROUBLESHOOTING.md#isaac-sim-51-启动后段错误r595)。

## 新笔记本上的验证清单

1. 安装 NVIDIA 580-open 驱动并重启，确认 `test-driver.sh` 通过。
2. 运行 `install-all.sh`、`test-all.sh`，检查 Whisper/YOLO JSON 中 `device` 为 cuda，Ollama `size_vram` 大于 0。
3. 选择笔记本麦克风，完成 `test-microphone.sh`，实际说中文并观察连续识别结果。
4. 对 12 GB RTX 5070 Ti，先核实内存和驱动，再运行 Isaac Sim 官方 Compatibility Checker 和基础场景测试。记录显存占用与目标场景结果。

本机驱动恢复需要保存工作后手动重启，再运行 `scripts/test-driver.sh`。本交付没有执行重启。
