# 分页文件迁移评估（2026-11-28）

状态：用户已明确“按这样移到d盘”。2026-11-28 17:34:13 已经管理员授权写入并复核配置，等待用户重启；尚未生效为新的活动分页文件。下方容量核对与待选方案为操作前历史，不得再次 Apply 或自动重启。

## 已写入的配置

- 所有驱动器统一自动管理：关闭。
- C:\pagefile.sys：初始/最大 2048 MiB。
- D:\pagefile.sys：初始/最大 32768 MiB。
- D:\DedicatedDump.sys：33025 MiB 专用崩溃转储支撑文件；不是正常分页容量。
- 内核转储模式（CrashDumpEnabled=2）及最终输出 %SystemRoot%\MEMORY.DMP 保持。
- 系统注册表与 Win32_PageFileSetting 均已复核；当前活动分页仍是 C 35206 MiB，因为没有重启。
- 写入前 D 空闲约 77.41 GiB，按配置创建文件后约剩 13.16 GiB。实际以重启后卷空间为准。

证据在 `pagefile-migration-20261128/before.json`、`applied.json`、`launcher.json` 和 `verification.json`。管理员进程退出码 0；原设置已备份。`migrate-pagefile.ps1 -Mode Restore` 可在管理员权限下恢复原设置，需要用户明确要求，不自动执行。

重启后运行 `migrate-pagefile.ps1 -Mode Verify`，核对启动时间变化、C/D 实际分页容量及 DedicatedDump.sys 存在和大小；如保护文件元数据读取被拒绝，需管理员只读复查。文件存在不能代替真实崩溃转储测试，本任务不会主动触发崩溃。

## 17:19 清理 D 盘后复核

用户清理后要求检查容量。实测 D 空闲 78,403,792,896 字节（73.0192 GiB），比 17:01 增加约 31.44 GiB。若 D 分页 32768 MiB、专用转储 33025 MiB（按安装的 32 GiB RAM 加 257 MiB 保守预算），D 尚余约 8.768 GiB。因此两份文件可放下，低于此前约 10 GiB 的建议余量，但无需为放下这套配置继续清理。C 小分页 2048 MiB，最终内核转储仍写 C:\Windows\MEMORY.DMP，C 原大分页释放后空间另计。

本轮仅检查容量，系统仍是 C 自动管理分页、CrashDumpEnabled=2，无 DedicatedDumpFile。没有申请或执行设置修改，没有重启。见 `pagefile-space-recheck.json`。微软官方容量说明已存 `microsoft-pagefile-sizing.html`；专用转储与正常分页分别占空间，32.25 GiB 为保守预留，不表示内核转储每次都这样大。

## 当前实际状态

证据为 `pagefile-current-check.json`，17:01:23 +08:00 读取：

- Windows 自动管理分页文件；活动文件仅 `C:\pagefile.sys`。
- 分配 35206 MiB（34.38 GiB），当时使用 6065 MiB（5.92 GiB），本次开机峰值 17311 MiB（16.91 GiB）。
- C 空闲 9.90 GiB，D 空闲 41.58 GiB；C/D/E/F 同属 Disk 0 NVMe SSD。
- CrashDumpEnabled=2（内核转储），输出 `C:\Windows\MEMORY.DMP`，未配置 DedicatedDumpFile。
- 模型位于 E，独立 ComfyUI 缓存及临时输出位于 F，未启用 fast-disk。本次讨论的是 Windows 分页文件，不是增加物理 RAM 或 GPU 显存。

## 待选择方案

### 立即迁移主要分页容量

- 关闭所有驱动器统一自动管理。
- D:\pagefile.sys 初始/最大均 32768 MiB（32 GiB）。
- C:\pagefile.sys 初始/最大均 2048 MiB（2 GiB）。
- 崩溃记录改为 Small Memory Dump（CrashDumpEnabled=3），保留小型转储；这会减少相比当前内核转储的诊断信息，须得到用户对此取舍的明确选择。
- 分页总量 34 GiB，比当前分配 34.38 GiB 略少；不据此保证 1080p 推理成功。
- 根据当前空闲量，重启释放旧分页文件后 C 约剩 42.28 GiB、D 约剩 9.58 GiB，实际受期间其他写入影响。
- D 为固定容量，避免自动增长继续耗尽 D；后续需要更高提交上限时先评估磁盘空间。

### 保留详细内核转储并释放 C 空间

- 可研究 D 主分页与 D DedicatedDumpFile 的配置；不能承诺仅把分页搬 D、C 留 1–4 GiB 就等价保留当前内核转储支持。
- 若给专用转储保守预留物理 RAM 加 257 MiB，再加 D 分页 32 GiB 和约 10 GiB 空闲余量，D 需要约 75 GiB 可用；当前不足，须先由用户确认可清理/移动的具体文件。
- 这只是保守空间预算，具体内核转储所需容量随运行时内核使用量变化；不表示内核转储每次必为 32 GiB。
- 专用转储占用与正常分页容量不能算成同一份空间；重启后生成 MEMORY.DMP 的目标空间也须计入。

## 执行边界

选择后先重新检查卷空闲量、活动分页配置、8190 队列；保存相关注册表值与回滚方式，再申请所需管理员权限。仅修改用户选择的配置，不删除正在使用的 pagefile.sys，不自动重启。重启前只能确认已配置，重启后必须通过 Win32_PageFileUsage 验证实际生效。

## 官方参考

- https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/introduction-to-the-page-file
- https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/how-to-determine-the-appropriate-page-file-size-for-64-bit-versions-of-windows
- https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/configure-system-failure-and-recovery-options

本地保存的 `microsoft-pagefile.html` 说明分页文件扩展提交上限并可用于支持系统转储。迁移同一 SSD 的分区主要重新分配可用空间，不构成新增物理内存或独立硬盘吞吐能力。
