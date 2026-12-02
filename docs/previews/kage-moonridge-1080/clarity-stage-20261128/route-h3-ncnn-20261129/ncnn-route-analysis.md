# h3-ncnn-vulkan FL2VA 可用性与文件容量核对

日期：2026-11-29。范围：只读源码/作者说明/Hugging Face 文件元数据，保存研究证据。没有安装、下载模型权重、启动推理或修改系统。

## 结论

该路线可以研究为 Vulkan 后端替代，但不是当前工作流的直接替换；本机是否更稳定或更快尚未实测。当前分区空间首先不满足官方模型部署。不能把 README 默认约 130 GB 说成绝对最低，也不能把少步优化误当成大幅减少模型下载。

固定源码 d95d151 的原版/少步 FL2VA 静态首尾图最小实用文件清单见 model-footprint.json。所有容量来自文件元数据加总，属于规划值，不是安装实测。GB 为十进制，GiB 为二进制。

| 组合 | 下载 GB | 下载 GiB | 另需 |
|---|---:|---:|---|
| FL2VA 基础文件，不下载 bank | 127.996 | 119.206 | 首次生成 bank |
| FL2VA 默认 50 点，仅 video bank | 129.412 | 120.524 | 流送临时文件/输出 |
| Larry 4 步，省略默认 bank | 128.776 | 119.932 | 首次生成少步 bank |
| Pika FL2VA 4 步或 8 步 HD 完整 LoRA | 131.908 | 122.849 | 首次生成少步 bank |
| pi 4 步普通 VAE adapter，不下载可选 bank | 128.519 | 119.692 | 首次生成 pi bank |
| pi 4 步普通 VAE adapter，含可选 video bank | 128.635 | 119.801 | 流送临时文件/输出 |

README 的先下载 T2VA、再增补 FL2VA 命令会同时留下 none 和 video 两个 50 点 bank。本次逐项文件计算为 130.353 GB（121.400 GiB）；不能只照说明中的近似数相加作为精确值。FL-only 可以不下载 none bank；少步时也可不下载默认 50 点 video bank，但运行时会生成相应缓存。

上述基础清单包括文本/视觉编码器、FL2VA DiT、调制构建器、视频 VAE decoder/spatial encoder、音频 VAE decoder 和小型 tokenizer/法律文件。静态首尾图不需要 temporal video encoder；没有输入音频，因此不需要 audio encoder。生成音频仍需 audio decoder。Ref2VA 专用 core/producer 不在此清单。

最大单文件为 h3/text_encoder/text_encoder.ncnn.bin，48.7608842 GB，即 45.4121122 GiB。不能把四个分区的空闲直接当作一个能容纳该文件的目录。模型下载外，作者要求 H3_WEIGHT_TMPDIR 所在盘另有数十 GiB 可用空间，下载缓存/断点临时文件、输出也尚未计入。当前机器空间与硬件实时数据另见 local-feasibility-evidence.json。

## 为何 pi 也不能直接删掉 26 GB 构建器

作者 README 明确要求保留 fixed-build 文件。源码还有直接证据：

- condition_tables.cpp 的 bank_model_key（第 141–157 行）无条件读取 core 与 producer 的 param/bin 指纹。
- 同文件第 223 行（便携 bank）及第 261 行（现场缓存）都调用它。pi 仅改变 schedule/header，未绕过模型指纹。
- modulation_builder.cpp 第 38–49 行：pi 确实不执行 producer 的神经网络计算，而使用 pi 专用权重；但此时上面的指纹检查已经发生。

因此，在不修改作者程序的前提下，fixed-build/modulations.ncnn.bin 的 26,142,079,912 字节仍需存在并可读取。理论修改源码后的特殊精简部署不在本次最小实用估算内，不能假称作者已支持。

## 工作流兼容性

1. 该程序读取 .ncnn.param/.ncnn.bin。现有 Q4_K_M GGUF 不是直接可用模型；仓库没有提供可直接复用本机 GGUF 的转换流程。无 Python/PyTorch 依赖指推理程序，不等于无需模型转换。
2. README 支持原版 H3、Larry/Pika Turbo 和 pi 普通 2/4 步 VAE adapters；当前本机 pi 为 4 步 DWD INT8，DWD 需要额外 pixel refiner，不能视作同一个可复用适配器。
3. 原本本机成功 Turbo 是 LightX2V 8-step 已融合 Q4（来源另见 turbo-source-490f6dca-README.md）。切换到 NCNN 的 Larry/Pika/pi，会同时改变模型/采样或精度，不能只归因为换后端。
4. FL2VA 的 -i 是首/尾等关键帧；Ref2VA 是参考模式且不接受 --last-image。当前本地同时使用身份/起镜参考及独立 0/119 帧 guide 的接法，无法按相同 CLI 原样复用。
5. 124 源帧的 NCNN 最终关键帧对应零基 frame 123，而不是本地当前的 frame 119。若只取前 120 帧，精确尾关键帧会被裁掉。须另设计结尾停留/剪辑或添加索引支持，不能宣称尾帧控制等价。
6. 帧数按 17k+5 对齐且最少 22，不能沿用本机 5 帧探针。1280×736/124 帧可以作为输入；若交付 1280×720，可上下各裁 8 像素。参考图需事先准备同一构图，第二关键帧的 cover resize/crop 会影响原图取景。
7. 默认 -l 50 是 50 个 schedule points、49 次前向间隔。不能把它的 -l 8 直接当成原工作流 8 次采样。Pika/pi 文件名/目录会选择其专用 schedule。
8. 有同步音视频生成，提示词可以表达音效/器乐 BGM，但音乐风格、听感和同步仍需真实试听；不能凭功能支持就保证和原片一致。

## 本机稳定性和清晰度判断

- 作者 1280×736/124 帧规划表为约 1.625 GiB RAM + 10 GiB VRAM；该表使用特定 T2VA/50点/rough 0 配置，不能当作本机首尾图的精确峰值。
- Radeon 780M 使用共享内存。models.cpp 会在 shared_heap 条件检查 RAM 是否足以覆盖计划 RAM+VRAM；两项不能各自与整块 32 GB 单独比较。
- 作者明确提示 mapped weight pages 可能令进程实际 RAM 超过规划预算；权重流送不等于不会耗尽物理内存。
- 作者性能样本是 RX9060XT/RTX3060 等独显，并无 780M 实测。完整片段每次前向比窗口大，即使调用次数更少，也不能保证比当前 Q4/3窗口更快。
- 稳定优先的试验应保持 rough 0；作者说明 rough/KV 复用会改变动作与声音。它不是免费提速且不能先用于已经存在动作缩水问题的对比基线。
- BF16 保留权重精度不等于自动保证更清晰；原片观感还涉及源分辨率、提示/动作/镜头、重建/后期和编码。需要同条件小样才能归因。
- 本轮仅评估，没有继续采样。当前 F 失败/保护中断以主任务日志为准。

来源：作者仓库 https://github.com/nihui/h3-ncnn-vulkan（固定源码 d95d151 快照）；模型文件元数据来源及逐项 bytes 见 model-footprint.json。README 和引用源码均保存于本目录，避免动态页面变化影响追溯。

