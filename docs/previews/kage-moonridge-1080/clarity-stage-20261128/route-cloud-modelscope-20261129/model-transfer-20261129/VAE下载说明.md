# 两份 VAE 的独立 ModelScope 下载工具

`fetch_vae_modelscope.py` 仅使用 Python 标准库，不需要 pip。固定下载两份已经核对文件名、大小和 SHA256 的 ModelScope VAE；不处理 Turbo Q4。

默认模型目录为 `/mnt/workspace/kage-h3-cloud/ComfyUI/models`，文件写入其 `vae/` 子目录。云端已通过截图确认个人持久空间 0.41 GB / 100 GB，不重复要求输入配额。两份权重合计 3,416,319,992 字节。

将这一个脚本放到云端后，在脚本所在目录运行：

```bash
python fetch_vae_modelscope.py plan
python fetch_vae_modelscope.py download
python fetch_vae_modelscope.py verify
```

不带参数只显示帮助。`plan` 只检查现有文件和大小；`verify` 做完整 SHA256 校验，缺文件或不一致返回非零，不联网、不补下、不把 `.part` 提升为正式文件。`download` 明确开始顺序下载，结束时已自动完整校验，最后一条应为 `all_verified`；通常不必再单独运行 verify。

需要不同模型目录时，每个子命令都可用 `--root /path/to/ComfyUI/models`。

下载中断会保留 `.part` 和对应 `.part.json`。再次运行同一个 download 命令可续传，但必须匹配来源记录和精确 HTTP 206 / Content-Range；服务器忽略 Range 时停止且不追加。已有不同正式文件不覆盖，下载大小或 SHA 不符不发布，网络错误不自动重试。只有整文件匹配原 SHA256 后才原子建立正式文件；文件系统不支持硬链接时保留已验证 `.part` 并报告，不覆盖。

原 `deploy-package/` 和 zip 未修改。本轮只做离线模拟 HTTP 测试，没有联网、下载权重或运行 GPU。
