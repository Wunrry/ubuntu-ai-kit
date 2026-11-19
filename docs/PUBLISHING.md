# GitHub 发布检查

公开仓库发布脚本、教程、依赖锁文件、[YOLO 测试照片及来源说明](../tests/fixtures/README.md)，以及经筛选的测试结果。模型、虚拟环境、录音、转写、安装日志和机器诊断数据保留在本地。YOLO 标注图由测试脚本在本地生成。

## 提交与推送

项目脚本和文档采用 [MIT 许可证](../LICENSE)。第三方软件、模型和测试素材各自遵循上游条款。

在本地审核暂存内容，再推送到 GitHub。Git 提交身份由维护者在仓库中设置，提交邮箱可以使用 GitHub 提供的 `noreply` 邮箱。

```bash
cd ~/ubuntu-ai-kit
git status --short
git diff --cached --stat
git diff --cached --check
```

确认暂存区只含公开文件后，提交并推送。通过 GitHub 克隆的副本已配置 `origin`。

```bash
git commit
git push
```

## 发布压缩包

用通过验证的提交创建标签，再在相应的工作树运行打包脚本。脚本从 Git 索引导出文件，因此请先确认暂存区与所发布的提交一致；未跟踪的日志和本地缓存不会进入压缩包。

```bash
git status --short
bash scripts/package.sh
(cd .. && sha256sum -c ubuntu-ai-kit.tar.gz.sha256)
```

将上一级目录生成的 `ubuntu-ai-kit.tar.gz` 和 `ubuntu-ai-kit.tar.gz.sha256` 附到对应的 GitHub Release。发布说明应区分 CPU 实测、CUDA 依赖解析和目标 RTX 硬件验证；详见[验证记录](VALIDATION.md)。
