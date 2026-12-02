# 云端重启只读核查

本目录包含两种入口，均不恢复旧生成任务、不下载/安装、不启动/终止服务、不读取凭据、不导入 Torch，也不全盘扫描。仅新建唯一的核查 JSON；旧工作目录和历史证据不写入。

- `cloud_recheck_quick.py`：83 行，可将全文放在云终端 `python - <<'PY'` 与结尾独立一行 `PY` 之间直接执行，无需上传。一次短 JSON，包含根目录、venv 解释器能否运行、Comfy 入口、三模型大小、当前父级 cgroup/host RAM、nvidia-smi GPU、8191 监听及队列数量。
- `cloud_recheck.py`：独立标准库全版，可上传后运行 `python cloud_recheck.py`。额外读固定路径的模型旧校验记录、sample/decode 的 job/history/audit，以及旧 export 摘要。不是重新执行这些脚本。可用 `--receipt /exact/previous-verification.json` 增加已知的历史校验 JSON，最多八份，不遍历目录查找。

两版默认读取 `/mnt/workspace/kage-h3-cloud` 与 `/mnt/workspace/kage-h3-deploy`，新报告写入 `/mnt/workspace/kage-h3-recovery`，文件名带 UTC 时间与随机后缀并使用排他创建。简版只有固定路径；全版支持 `--root`、`--deploy-dir`、`--out-dir`。

解释结果时保留这些区别：

- `size_matches` 仅代表文件大小相同，`fresh_sha_verified` / `fresh_model_sha_verified` 永远为 false。本次不重读约 15 GB 模型计算 SHA。历史 receipt 是过去的声明，不证明重启后当前字节无变化；缺 receipt 也不证明文件损坏（原 verify 命令可能只输出终端）。
- venv 只以 `-I -S -B` 执行标准库 `sys` 输出版本，确认解释器可运行；不验证 Torch/torchvision ABI、模型加载或推理稳定性。
- 内存同时给原始 cgroup 余量和保守可回收估算。估算只加 inactive_file 扣 dirty/writeback/shmem，结合父级上限及 host MemAvailable 取小值；缺关键计数回退原始余量。没有 cgroup 信息会明确标记上限未核。
- GPU 用 `nvidia-smi` 查询当前总量/空闲，最长 6 秒；不启 CUDA/Torch。无工具或驱动不通就返回缺失/错误，不能据此判模型运行失败。
- 8191 先做本机 TCP 检查；有监听才 GET 固定 `http://127.0.0.1:8191/queue`。禁代理和重定向，不发送 POST；未核实该进程身份。队列内容仅输出数量与全版的合法 UUID，不返回提示词或原始图。
- 全版 `recorded_state` 与 audit 成功字段均为历史记录，不能当成当前运行状态或新的媒体验收；只对少量明确命名的输出做 stat，未重新解码/哈希。

验证：`test_cloud_recheck.py` 的 21 项 CPU/offline 测试通过；覆盖父级限制、v1/v2 缓存保守口径、超限计算、缺/坏 JSON、假 SHA 成功、历史中断、UUID错配、输出路径越界、唯一写入、不泄露队列提示词、无监听不请求、GPU超时、venv隔离参数、简版假目录全流程。测试与本目录准备均不是云端实测。

本轮未运行云命令、恢复 GPU 任务、修改旧图/模型/媒体或改 AGENTS/接续。
