# hf-mirror Q4 有界探针（2026-11-29）

本地测试固定 revision / 精确文件路径可得到正确大小和 GGUF 标识，但重定向经过云端已无法连接的 `huggingface.co`，**没有证明它能替代云端的主站下载路径**。

- 第三方入口：`https://hf-mirror.com/ChrisColeTech/minimax-h3-turbo-GGUF/resolve/490f6dca88bd4ee9aac76a0055e5ee5793a18237/split/diffusion_models/minimax_h3_fl2va_turbo_Q4_K_M.gguf`。
- 实际链：`hf-mirror.com` HTTP 308 → `huggingface.co` 同一个固定 resolve 路径 HTTP 302 → `us.aws.cdn.hf.co`。
- HEAD 最终 HTTP 200，Content-Length `11388228544`，Content-Type `application/octet-stream`。
- GET `Range: bytes=0-15` 最终 HTTP 206，Content-Range `bytes 0-15/11388228544`，Content-Length `16`。
- 只读取 16 个权重字节，十六进制 `4747554603000000aa02000000000000`，前四字节为 `GGUF`。
- ETag 为 `2622429309874b474dbe04f6506f55099f14be6e1b754a1efdc3e896864dca55`，不能当作整文件 SHA256。
- 真正下载后仍须匹配原始 SHA256 `bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2`；这次没有整文件校验。
- 本次探针没有使用 token、cookie、环境代理或用户媒体。签名查询参数未记录到证据。

原始结构化结果为 `hf-mirror-q4-probe.json`，一次性探针源码为 `probe_hf_mirror_q4.py`。只做 HEAD 和严格小范围读取，没有下载完整权重，没有修改任何生产下载器。

云端已对同一官方 resolve 做 IPv4 / HTTP1.1 HEAD 而超时，此镜像仍需经过该主站，因而建议继续本机已核验文件上传备用。不能用本地有界测试成功冒称云端可下载或完整权重哈希已通过。
