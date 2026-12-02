# 忍者 F · 魔搭 A10 部署包

2026-11-29。本包已在本机做 CPU 检查，尚未上传、在云端安装或运行 GPU。截图显示 NVIDIA A10 / 23028 MiB 显存、28 GiB RAM、PyTorch 2.13.0+cu130；这是截图时状态，开始前以预检为准。Python 版本、torchvision 兼容性、网络和个人剩余存储配额尚待云端验证。

保留原 LightX2V Turbo Q4、8步、seed11270431、完整动作与日式 BGM 提示、开场 C24/身份参考/尾 guide119。原生1280×736、124源帧、24fps，交付前120帧上下各裁8像素，得到1280×720五秒。首次保留56/22内部重叠窗口。编码缓存不是本机第4步的采样存档；云端从噪声重新采样。包中不含14.805GB模型权重。

## 1. 上传后先只运行预检

把 `kage-h3-cloud-deploy.zip` 上传到云端 `/mnt/workspace`，解压得到 `/mnt/workspace/kage-h3-deploy`。以下命令在云端终端逐步执行。每一步检查结果再进入下一步，失败不继续粘贴后续命令。

```bash
cd /mnt/workspace
unzip -n kage-h3-cloud-deploy.zip
cd /mnt/workspace/kage-h3-deploy
python preflight.py preflight --network --out /mnt/workspace/kage-h3-preflight.json
```

先把预检结果交给 Codex 复核。预检只读取资源并请求少量公开元数据，不下载模型、不启动 ComfyUI、不提交生成。它会核对容器实际内存限制、CUDA/Torch/torchvision、Python、可用磁盘和网络。当前固定依赖要求 Python ≥3.12；不满足时应调整部署依赖或云镜像，不能直接升级已有 CUDA 栈。网络元数据成功也不能证明数GB模型能下载。

NAS `df` 中的巨大空余是共享文件系统容量，不是个人配额。先在平台确认自己的剩余存储；下载器要求模型尚缺大小加6GiB余量，三模型全缺时至少19.788GiB。安装依赖也占空间，安装后应重新确认剩余配额。网络不可达时保留报错，不自动换不明镜像或反复下载。

## 2. 安装固定代码和依赖

预检通过且空间充足后，用云镜像原有 CUDA PyTorch 所在的 `python` 执行：

```bash
python setup_cloud.py plan
python setup_cloud.py install
python setup_cloud.py check
```

安装到 `/mnt/workspace/kage-h3-cloud` 的独立 `.venv`，继承原 CUDA PyTorch。安装器先解析依赖计划，拒绝修改 torch、torchvision、torchaudio、Triton 和 CUDA 包，再按计划中的 wheel 哈希安装。`check` 在 CPU 模式检查节点导入，不加载模型。首次使用现成编码缓存，不需要 `--with-clipproj`。提示词或参考图改变后，需另补文本模型/ClipProj并重新编码，不能继续复用本缓存。

## 3. 下载并校验三个模型

```bash
python fetch_models.py plan
```

确认安装后的真实个人剩余配额，再执行下载。下面使用交互输入，不能照抄 NAS `df` 的数值：

```bash
read -r -p '已确认的个人剩余存储 GiB: ' KAGE_QUOTA_FREE_GIB
python fetch_models.py download --quota-free-gib "$KAGE_QUOTA_FREE_GIB"
python fetch_models.py verify
```

默认下载到 `ComfyUI/models`。完整 SHA256 通过才视为模型可用；`.part` 文件的大小不是完成证据。下载中断后保留部分文件，显式重试可按严格 Range 续传。已经完成但哈希不符的目标不会被覆盖。更多说明见 `FETCH_MODELS.md`。

## 4. 准备任务并启动本机回环服务

```bash
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py prepare --mode windowed
```

准备只核对并复制编码缓存、建立新任务计划，不开始采样。已有任务计划不能重复准备。另开一个云端终端，运行服务并保留这个终端：

```bash
/mnt/workspace/kage-h3-cloud/.venv/bin/python /mnt/workspace/kage-h3-cloud/ComfyUI/main.py \
  --listen 127.0.0.1 --port 8191 \
  --input-directory /mnt/workspace/kage-h3-cloud/run/input \
  --output-directory /mnt/workspace/kage-h3-cloud/run/output \
  --temp-directory /mnt/workspace/kage-h3-cloud/run/temp \
  --disable-auto-launch --cache-none
```

模型目录采用 ComfyUI 默认 `models`；不传 `--models-directory` 或改变 `--base-directory`。无需公网端口。若终端关闭会结束前台服务，应先保证云终端会话保持；本包不自动创建后台服务。

## 5. 采样、解码、导出

回到包目录的控制终端，先核对服务与模型，再单次提交：

```bash
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py check --live
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py sample
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py monitor --stage sample --interval 5
```

必须看到 JSON `state: success` 且采样潜变量审计成功，才进入解码。退出码0本身不代表任务成功。请求已发送但回复不明确时只查 `status`，不能重发 `sample`。监控连续低内存/低磁盘时仅请求中断本任务，不自动重启。

```bash
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py decode
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py monitor --stage decode --interval 5
```

`decode` 验证已保存的音画潜变量，向同一服务请求卸载采样模型，并等待显存释放确认后再提交。等待超时不会提交解码，应先检查服务状态。解码再次得到 `state: success` 后执行：

```bash
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py export
```

导出验证完整124源帧及时间戳，保留前120帧、精确裁切为720p，使用CPU编码；生成音轨的AAC数据和前5秒解码样本保持。输出实际路径以 `export` 返回的记录为准。仍需正常速度检查人物、忍者镖、跨屋动作、环境动态和主观试听；技术通过不能代替视觉验收，不自动替换游戏素材。

## 状态与恢复

```bash
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py status --stage sample
/mnt/workspace/kage-h3-cloud/.venv/bin/python run_cloud.py status --stage decode
```

状态保存在 `run/jobs/{sample,decode}`。只查询已提交阶段。`submission_unknown`、`missing_from_queue_and_history`、`completed_unverified`、服务PID改变或资源保护均需检查原记录，不能删除记录后盲目重提。采样审计已成功落盘后可在确认空队列的前提下重启服务再解码；旧采样的在线status会拒绝由新PID认领，但解码可验证磁盘上的既有成功审计。

`prepare --mode full` 是另外的124帧整段实验，尚未验证A10峰值，不作为首次默认。相同seed也不保证不同硬件逐像素一致。实际速度、峰值和五秒稳定性须以这台云实例实测为准。
