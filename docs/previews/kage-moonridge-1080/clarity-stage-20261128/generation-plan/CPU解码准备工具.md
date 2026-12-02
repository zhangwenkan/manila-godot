# CPU 解码准备工具

工具：`.godot/clarity-lab/prepare_decode.py`。只处理已成功采样的文件，不导入ComfyUI，不连接8191，不启动服务、不载入模型、不调用GPU，也不卸载或提交任务。父流程必须另行确认采样模型卸载、队列和资源后才提交解码。

必需参数为采样 `history.json` 和一个新的证据目录，runtime输入／输出默认采用本项目 `.godot/clarity-lab/runtime/input`、`output`。也接受明确的工作区内 `--input-root`／`--output-root`。历史可为单条记录或 `{UUID: record}`；多条历史须提供 `--prompt-id`。当前只支持已审核的640×384／124帧图，768候选不能传入。

用法模板（将尖括号内容替换成实际路径，本例没有执行）：

```powershell
& 'E:\AI\minimax-h3-minimal\ComfyUI_windows_portable\python_embeded\python.exe' -B -X utf8 '.godot\clarity-lab\prepare_decode.py' --history '<真实采样阶段>\history.json' --out-dir '<本轮任务的新解码准备证据目录>'
```

工具会：

1. 要求 `status_str=success`、`completed=true`，拒绝失败／中断事件或混杂UUID；核对原始prompt中的640×384／124帧、8步／seed、模型及首尾0／119和音画分离连接。
2. 只从真实 `outputs[202].latents` 与 `outputs[203].latents` 各取唯一定位，不猜序号、不选目录最新文件；限制在给定output根内。
3. 使用CPU读取safetensors，确认格式标记、视频 `[1,24,37,24,40]`／音频 `[1,32,2,207]`、float32／float16／bfloat16及全部数值有限，记录SHA256／大小／最值。源文件保留。
4. 将两文件复制到input根的角色＋SHA前16位唯一名；已存在且同SHA可复用，不同内容拒绝；复制后再核对源和目标SHA。
5. 输出 `decode.api.json` 和 `preparation.json`，填入真实文件名并让输出前缀包含原采样UUID。它们保持 `prepared_not_submitted`；`sampler_models_unload` 明确未在此检查或执行。新目录已有上述文件会拒绝，避免覆盖已准备的证据。

父流程可将输出图交给 `comfy_lab.py submit --stage <新阶段名> --request <decode.api.json>`，但只有在卸载等检查完成后才执行。该命令不是本工具的自动行为。最终空间裁切、取前120帧和1080p超分仍是后续阶段。

本轮已使用明确命名的合成CPU latent进行11项测试，涵盖单条／UUID历史、相同SHA复用、失败／未完成历史、歧义UUID、路径越界、错误形状／尾帧、NaN、整数类型及同名不同SHA拒绝；见 `compatibility-audit/decode-staging-selftest.json`。没有读取任何真实新采样任务作为输入，也没有向真实runtime/input复制潜变量。合成测试文件不可用于实际解码或当作角色生成结果。
