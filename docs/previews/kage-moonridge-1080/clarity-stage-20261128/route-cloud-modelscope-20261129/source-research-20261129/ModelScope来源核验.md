# ModelScope 同文件来源核验（2026-11-29）

结论：三份必需权重中，两份 VAE 在 ModelScope 的 `Comfy-Org/MiniMax-H3` 仓库找到了与 `migration-manifest.json` **文件名、完整字节数、SHA256 全部相同**的元数据。Turbo Q4 主模型尚未找到相同来源，不能宣称三份权重已可全部从 ModelScope 下载。

本轮仅请求公开仓库元数据、官方 SDK 搜索/地址源码和 HEAD 响应头；下载权重字节数为零。未修改部署下载器，未安装软件，未上传缓存/参考图，也未运行 GPU。以下来自本地网络检索，不能代替云端的连通性和个人配额核查。

| 必需文件 | 字节数 | ModelScope 结果 |
|---|---:|---|
| `minimax_h3_fl2va_turbo_Q4_K_M.gguf` | 11,388,228,544 | 未找到相同文件 |
| `minimax_h3_video_vae_int8_convrot.safetensors` | 2,811,065,184 | 同名、同大小、同 SHA256；固定版本 API HEAD 成功 |
| `minimax_h3_audio_vae_fp32.safetensors` | 605,254,808 | 同名、同大小、同 SHA256；固定版本 API HEAD 成功 |

完整比较和可用 API 地址在 `modelscope-match-report.json`。VAE 合计 3,416,319,992 字节；缺少的主模型为 11,388,228,544 字节。

## 两份 VAE 的证据

- 仓库文件元数据：`modelscope-comfy-org-files.json`。
- 视频固定 revision：`28f23183b0ec49739a0c01184f04384e5470042e`，SHA256 `52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e`。
- 音频固定 revision：`dcdcca14e93e72d8cba0b6312771cf0779e85cc1`，SHA256 `8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48`。
- 各固定 revision 重新查询仍匹配，保存在 `pinned-minimax_h3_*.json`。
- 官方 SDK 的下载 URL 模板来自 `modelscope/modelscope` 的 `modelscope/hub/file_download.py`：`https://modelscope.cn/api/v1/models/{model_id}/repo?Revision={revision}&FilePath={file_path}`。
- 上述 API 地址的 HEAD 均为 HTTP 200、`application/octet-stream`，Content-Length 分别与两份期望字节数一致；见 `vae-api-head-probes.json`。
- `/models/.../resolve/...` 路径只返回无类型、无长度的 HEAD 200，不能证明它是权重地址；此观察保留在 `vae-head-probes.json`，不作为可用下载源。
- 仓库身份元数据保存在 `modelscope-comfy-org-repo.json`：可确认位于官方 ModelScope 平台的 Comfy-Org 命名空间，`CreatedBy=systemd`、`IsCertification=4`。没有查证该枚举的含义，不将其扩写成作者本人上传或某种官方认证。
- 元数据相同仍须在真实下载完成后做本地整文件 SHA256；本次没有做这一步。

## 主模型检索边界

目标 SHA256：`bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2`。

1. 同名仓库 `ChrisColeTech/minimax-h3-turbo-GGUF` 的目录 API 返回 `Code=10010205001` / `record not found`；错误观察保存在 `modelscope-chriscoletech-turbo-files.json`。这是单个仓库路径的结果，不代表全平台不存在该文件。
2. 使用官方 `modelscope-mcp-server` 的搜索 API `/api/v1/dolphin/models`，按其公开只读 PUT 搜索参数，搜索精确主模型名、`ChrisColeTech`、`h3 turbo gguf` 均为零结果；原始响应保存在 `search-*.json`。
3. `minimax-h3-turbo` / `minimax_h3_turbo` 返回 29 个仓库，`minimax-h3-GGUF` 返回 24 个仓库。仅模型名搜索不能排除某个其他名称仓库内部藏有目标文件。
4. 已检查 `lightx2v/Minimax-h3-Turbo`、`Wuli-Art/MiniMax-H3-Turbo`、`joyfox/MiniMax-H3-Turbo`、`ReSerendipity/MiniMaxH3-workflow-12GB` 的完整文件元数据，没有目标名字或目标 SHA256；原始响应为 `candidate-*.json`。其他 GGUF 候选的补充核验若完成，另记录。

本地使用的是已融合 LightX2V 8 步 LoRA 的 ChrisColeTech Q4_K_M 文件。ModelScope 上的原始 GGUF、独立 Turbo LoRA 或其他作者的重新量化，即使模型类别相似，也不是这里要求迁移的同一文件，不能为解决下载问题直接替换。

当前可落实的后续是：两份 VAE 可在云端先验证这两个 API 的可达性；主模型继续找同哈希源，或在得到授权后传输本地已核验权重。不同模型组合应作为新方案单独评估，不能标成原 F 配置的等价迁移。个人剩余配额仍需独立确认，不能用共享 NAS 的 `df` 数字替代。
