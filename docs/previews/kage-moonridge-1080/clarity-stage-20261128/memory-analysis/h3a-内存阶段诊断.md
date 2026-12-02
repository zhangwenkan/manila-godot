# h3a-sample 内存阶段诊断

2026-11-28，纯只读核对本轮 job/history/events、原 0.44.0 服务日志与本机源码。没有修改原环境、保护阈值、启动参数或模型，也没有启动、重启、提交和执行 GPU 操作。

结论：本次是**DiT 加载阶段持续低物理内存触发主动保护中断**，不能记作显存 OOM、驱动崩溃、死锁或高分辨率推理已失败。把编码和采样彻底分开，是降低同时驻留的合理下一步；释放效果和提高分辨率后的峰值都尚未实测。

## 本轮发生了什么

任务 `efaffdd4-2f5b-4006-a9be-360859c0b72e`，640×384、124 源帧、Turbo Q4_K_M、8 步、seed 11270431。

| 本地时间 | 可用 RAM GiB | 服务 RSS GiB | 系统提交额度余量 GiB | 对应证据 |
|---|---:|---:|---:|---|
| 18:59:52 提交前 | 16.041 | 未采样 | 44.964 | job.json |
| 19:00:11 | 9.887 | 7.278 | 38.203 | 编码器已加载；日志显示 4633.34 MiB |
| 19:00:41 | 11.836 | 5.928 | 37.462 | 视频 VAE 加载阶段日志已出现 |
| 19:00:51 | 7.103 | 10.355 | 34.331 | VAE guide 编码及转入 DiT 加载附近 |
| 19:00:56 | 2.415 | 15.394 | 31.785 | DiT 加载区间 |
| 19:01:01 | 0.147 | 20.329 | 27.942 | 第一条低于 1 GiB 样本 |
| 19:01:06 | 0.132 | 22.331 | 26.071 | 第二条低于 1 GiB 样本 |
| 19:01:11 | 0.432 | 22.009 | 23.417 | 第三条低于 1 GiB 样本 |
| 19:01:12 | 以上一条采样值触发 | — | 23.417 | 向当轮 UUID 发定向 interrupt |
| 19:01:17 监测读到结束 | 8.838 | 12.968 | 25.378 | history 为 execution_interrupted，无输出 |

三个低内存采样点间隔约 5 秒，首尾跨约 10 秒；这不等于持续精确测量了 15 秒。最低已采样可用 RAM 为 0.132 GiB，RSS 峰值为 22.331 GiB。RSS 不是本进程全部 GPU/共享内存的完整计量，不能直接把它当作总物理占用。

服务日志顺序为：Qwen 4633.34 MiB loaded；随后部分卸载 1185.27 MiB、仍加载 3448.07 MiB；视频 VAE 2665.86 MiB loaded；Requested to load MiniMaxH3；定向 interrupt；DiT loaded partially，4715.77 MiB loaded、6437.72 MiB offloaded、62.02 MiB buffer；Processing interrupted。未记录完成任何 8 步采样进度，也没有输出 latent。不能把中断前看到的模型加载量理解为已开始并完成采样。

history 的 status_str 是 error，但实际消息只有 execution_interrupted；没有 execution_error、torch.OutOfMemoryError 或 Fatal Abort。本轮 F 盘仍 12.366 GiB，C/D 约 41.900/13.193 GiB；中断触发原因只有可用物理 RAM，提交额度和磁盘未触发保护。系统仍有 23.417 GiB 提交额度，说明分页容量没有耗尽，**不说明 GPU 下次分配一定能成功，也不说明可以安全忽视极低物理内存**。

19:01:57 的卸载请求事件记录 `resources_before.available_ram_gib=19.979`。这代表调用 `/free` 之前已回升到该值，不能将这个数值直接作为该次 `/free` 的释放成果。父代理另于 19:06:15 读到 RAM 19.155 GiB、提交余量 41.085 GiB、API 显存 free 10,390,056,960 bytes / total 13,136,642,048 bytes，队列全空；这是空闲快照，不能预测采样峰值。

## 为什么 cache-none 没有自动解决所有驻留

本机 execution.py 的 CacheSet 在 `--cache-none` 下使用 NullCache，目的是关闭可复用中间节点缓存。它不等于“每执行完一个节点就保证所有模型、GPU allocator、临时引用和共享 RAM 全部释放”。model_management.py 有独立 `current_loaded_models` 列表；free_memory 按设备可用量选择部分或全部卸载。其非动态路径没有用 `ram_required` 建立一个系统物理 RAM 余量保证。

当前 `--disable-dynamic-vram` 已保留，日志中的 storage policy 为 fast_disk=False。TE、VAE、DiT 的 GPU offload device 都可为 CPU。将 GPU 权重移到 CPU 是改变驻留位置，通常仍需要主存承载；在 780M 共享系统内存的机器上，不能将 GPU 报告的余量与物理 RAM 相加计算可用容量。

本次图使用 `CLIPLoader + ClipProjApply`。ClipProjApply 只包装现有 CLIP；它不是配置 resident 模式的 ClipProjDeviceLoader。没有证据证明本次 Qwen 被固定在 GPU 而禁止卸载。原 ClipProj pin/unload 钩子存在，不应据此误归因本次内存压力。

## 编码落盘再单独采样的收益和边界

建议按职责分成三阶段，但每段仍对应同一完整五秒视频，**没有视频片段拼接**：

1. 编码阶段只加载 Qwen/ClipProj 和首尾 guide 所需视频 VAE。保存最终 conditioning 全部嵌套张量/元数据，以及初始 AV latent；不加载 DiT。
2. 编码成功后校验文件和张量一致性、卸载模型并清理节点引用；采样阶段只加载 DiT、已落盘 conditioning/AV latent、相同 seed/采样器/sigma/8 步，最后保存采样后的音画 latent。
3. 采样结果落盘验证后释放 DiT，再独立 VAE 解码。解码失败能够重新解码已有 latent，不必重算动作。

从日志看，编码器约 4.52 GiB、视频 VAE 约 2.60 GiB 的加载权重，是有意义的阶段重叠对象。**不能将两者相加后声称一定省 7.12 GiB**：它们有部分卸载、引用释放和页换入换出；本次采样时实际同时保留多少，日志没有完整张量级证据。DiT 的自身权重、CPU/GPU副本、反量化和 attention/MLP 激活仍存在；分阶段不能消除这些峰值。

只“分成两张图”或只执行 offload 不足以确认收益。若同一服务内卸载后 RAM/RSS/设备内存未回到接近空闲状态，应先处理残留引用，或者使用经确认空闲后的新进程边界。新进程最容易明确排除旧图模型残留，但仍不能保证高分辨率可跑。复用同服务时 `/free` 会触发 unload_all_models、executor.reset、gc.collect、soft_empty_cache；必须等实际完成并读回资源。

序列化不能只保存文本 embedding。`MiniMaxH3AddGuide` 将 `minimax_keyframes` 加到 conditioning，其中有 resolved_frame_index 和 VAE latent；首帧 0 和尾帧 119 及其张量都必须保留。ReferenceToVideo 还可能有 modality/引用等字段；本次图没有接 ReferenceToVideo 的可选 vae，不能私自额外增加 VAE 图像参考。AV 为 NestedTensor 音画对；原张量 shape、dtype、数值与嵌套结构应往返核验。编码后改目标尺寸时，必须重新准备该尺寸的 guide/AV latent，不能只换采样器宽高或直接沿用 640 conditioning。

## reserve、lowvram 与分页

- 当前 reserve 是 `12.234451293945312 × 0.25 = 3.058612823486328 GiB`。它覆盖 EXTRA_RESERVED_VRAM；源码的 minimum_inference_memory 另加 0.8 GiB，因此最低预算为约 3.8586 GiB。它是权重加载时保留的预算，不是预先分配的真实缓冲，也不是操作系统留给用户的物理 RAM 保证。
- 增大 reserve 会倾向减少 GPU 常驻权重、增加 offload/搬运；减小 reserve 可能让更多权重留 GPU、挤压激活空间。共享内存机器上二者都不保证减少系统 RAM 峰值。当前未发现必须调 reserve 的直接证据，先做模型阶段隔离更容易解释结果。
- 本机0.44的 load_models_gpu 对 LOW_VRAM 和 NORMAL_VRAM 进入相同的部分加载预算公式；本次NORMAL也已实际部分加载 DiT。单独加 `--lowvram` 不是“把全部推理改硬盘”开关，更不保证额外降峰。它还会改变 text_encoder_device 的选择：LOW_VRAM 通常把编码器放 CPU，可能变慢，主存压力仍在。拆编码后单独采样不再加载 TE，这个区别更小。
- `--cpu-vae` 可以避开VAE的GPU常驻，但VAE权重/激活仍要占CPU内存，并可能非常慢；fp16/CPU算子兼容性也需要独立验证。分阶段后的VAE解码可单独衡量，不要为解决DiT加载峰值同时改多个变量。
- 当前D盘分页增加了系统提交容量，不是新的高速物理RAM或显存；GPU运算仍要求合适的设备分配和实际工作集。中断时提交额度没有耗尽。继续扩分页或降低RAM保护阈值，不能据此证明更稳定。

保留现有持续 1 GiB RAM 保护，不通过放任页交换来宣称“能跑”。资源监测不是驱动级保护，采样间隔也可能漏过短峰；没有崩溃只表示此次保护正常结束。

## 原生清晰度阶梯

| 原生画幅 | 16:9有效画面 | 同124帧相对640×384像素/latent空间量 | 相对旧640×480面积 | 当前证据 |
|---|---|---:|---:|---|
| 640×384 | 上下各裁12 → 640×360 | 1.00 | 0.80 | 本轮单图在加载DiT时被RAM保护中断；隔离编码后尚未完成 |
| 768×448 | 上下各裁8 → 768×432 | 1.40 | 1.12 | 仅准备/静态检查，不等于能运行 |
| 960×544 | 上下各裁2 → 960×540 | 2.125 | 1.70 | 仅可行性候选，尚未准备完成或实测 |

124帧的video latent时间维是37，空间为H/16、W/16：三档分别 `[1,24,37,24,40]`、`[1,24,37,28,48]`、`[1,24,37,34,60]`。这些是已安装节点规则推导值，不是已生成结果。面积比有助比较工作量；不能把总RAM或耗时简单按1.4/2.125倍外推，因为模型权重近似固定、激活/参考/attention与加载峰值不同。

先证明隔离后的640完整124帧采样及独立解码能成功，并记录TE→DiT→VAE三个阶段余量，再把768作为下一档；960应在768完成且有可用余量后单独评估。短5帧只验证部分兼容性，不证明完整五秒稳定。本次没有完整640采样数据，当前空闲19GiB不能推出768或960一定成功。

提高分辨率不是提高清晰度的唯一变量：

- 当前提示仍含 `brief natural motion blur`。快速跃起若源头生成了模糊，更多像素也可能只是更高分辨率的模糊；应单独考虑让脸/外轮廓保持可读，把模糊限制到背景或少量次要运动，但改变措辞不保证完全消除。
- 起图来自1920×1088 outpaint源，内容有VAE重建和原素材质量上限；收图是已有图的裁切。更大的输入尺寸不等于存在更多真实细节；逐级检查人物轮廓、衣料、眼睛和最终裁切。
- 原生视频VAE是INT8 convrot且以fp16运行，采样用Turbo Q4/8步。量化和VAE可能影响细纹，但目前没有同latent对照证明它们是本次模糊主因。保留同latent可让未来解码对照只改变解码路径，避免动作也变化。
- 保存原生无损PNG、避免反复有损视频转码，才能区分模型模糊和编码损失。用户现已指出默认SR的全身运动边缘锯齿，静态接触表的“未发现明显断裂”不推翻用户正常速观感；SR目前撤下默认交付路线。

## 本轮服务的安全关闭建议（没有执行）

当前记录session `20261128-185805-79a2798b`、PID `16684`、creation time `1795863485.648204`。服务若需加载新隔离节点，需要父代理在用户确认推进后另行处理。先用 `comfy_lab.ready_launch()`核对原Python、完整命令行、session和8191监听确属记录PID；再断言上述PID/creation time一致，确认运行/等待队列都空。最终操作前再次 `owned_process(launch)`复核，对这个 psutil.Process 对象执行定向 terminate，再wait最多15秒，最后核对原PID消失、8191监听消失，保存关闭证据。

Windows的 psutil.terminate 对应 TerminateProcess，属于定向终止，**不能记录成正常优雅退出**。原server未提供shutdown API，`/free`只是卸载请求。不要按python名称批量关闭、不用taskkill进程树、不杀其他端口服务，也不自动重启或重提UUID。本报告阶段遵守“先报告内存，确定后再开始”，没有执行关闭。

## 源码和证据位置

- `.godot/clarity-lab/runtime/jobs/h3a-sample/job.json`、history.json、events.jsonl。
- `.godot/clarity-lab/runtime/runs/20261128-185805-79a2798b/launch.json`、stderr.log、events.jsonl。
- 原 `ComfyUI/comfy/model_management.py`：573 lowvram状态、887 reserve、893 free_memory、940 load_models_gpu、1021部分加载、1213文本设备、2171全卸载。
- 原 `ComfyUI/execution.py`：121 CacheSet、152 NullCache；原 `ComfyUI/main.py`：417–434卸载/reset/GC；原 `custom_nodes/ComfyUI-ClipProj/clipproj_nodes.py`：809 ClipProjApply。
- 原 `ComfyUI/comfy_extras/nodes_minimax_h3.py`：51时间维、92 AV latent、202 guide、301 ReferenceToVideo。
- 本轮 generation-plan/prepare_plan.py、准备说明.md、director.txt。

分析范围仅为已落盘运行和源码，没有为上述参数建议做新的GPU实验。
