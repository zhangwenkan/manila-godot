# 安卓手机预览

## 后续计划：Loading → 主界面

2026-11-29 用户要求记录：后续预计制作 Loading 加载界面，加载完成后进入主界面。本次只记录意向，不实施。界面视觉、进度展示方式与主界面细节暂未确定。

## 2026-11-29 灰屏修复 v2（当前）

用户后续真机反馈：vivo X Fold5 已可进入游戏，先显示 Godot 启动画面，约5–6秒到主界面。启动成功得到用户确认，性能和全部交互尚未验收。代码同步加载场景、贴图、碰撞、反射及船只，最后创建UI；未做真机阶段计时，不能把等待全部归于某一项。

用户 vivo X Fold5 安装 v1 后持续超过一分钟灰屏。Android 30 x86 临时模拟器保留 v1 的所有游戏资源和 Java，只替换官方 x86 库后，正常启动日志明确报出 `water_noise.png`、`fleet_boat_mcp.glb`、`pier_working_mcp.glb`、`pier_broken_mcp.glb`、`harbor_landing_mcp.glb` preload 不存在，导致主脚本编译失败。主场景虽然走新版美术，这些旧资产仍被常量预加载，因此必须打包。

此前从工程目录运行 APK 资源 ZIP 会借用本地工程文件，不能证明包完整；在空临时目录同时设置 cwd 和 `--path` 后，桌面也重现同样错误。下方首轮“包内检查通过”的结论据此撤回。

修复包：`builds/android/manila-preview-v2.apk`，版本 `0.1.1-preview.20261129` / code 2，488,314,091 字节（465.7 MiB），SHA256 `690a7b584492f7650d0277d92062057351ad6e61f3e7688dee5ce0d1716958b5`。同包名、同签名，可以覆盖安装。补入上述五项及未完整导出的角色卡脚本/主题/字体共八项，未改变游戏逻辑、Mobile 渲染器或美术。

验证：295 张纹理负载、所有包内脚本的字面量 preload、ZIP、签名、旧新证书一致性通过；独立空目录运行验证主场景、9 组沿岸资产、3 船、地形纹理、6 角色、5 视频、确认与掷骰航行；独立空目录 Mobile/Vulkan 实际渲染港口及选人画面通过。安卓模拟器 v2 安装成功，但 SwiftShader 软件 Vulkan 报 present error 5，未完成安卓视觉验收；vivo 真机复测仍待用户。不能把桌面或模拟器结果当成真机流畅承诺。

证据在 `.godot/android-preview/`：`android-game-v1.log`、`isolated-v1.log`、`rejected-v1-preloads.log`、`isolated-smoke.log`、`isolated-render-v2.log`、`render-mobile-harbor.png`、`render-mobile-menu.png`、`package-audit.json`。旧 v1 APK保留；修复审计副本为 `builds/android/package-audit-v2.json`。

可复用流程：先 `tools/android_preview/build.ps1`，再用 Python 运行 `tools/android_preview/inspect_package.py`，最后 `tools/android_preview/verify_package.ps1`。默认均使用 v2 文件名；检查脚本固定独立临时 cwd/--path，并检查错误文本与交互完成标志，避免引擎 exit 0 掩盖脚本错误。

下载服务已改为 v2，使用 `serve_preview.py --bind 192.168.2.9 --port 8765 --apk manila-preview-v2.apk --reuse-url`，保留原二维码地址。新服务 PID 12344（仅历史记录，操作前核身份）；完整 HTTP 下载 SHA 与本地一致、源文件路径返回404。更新服务仍需重启，因为长度/哈希在启动时缓存；`--reuse-url` 只接受已保存的相同主机/端口。现有防火墙范围未变。临时模拟器已退出，无真机日志或连接。

## 首轮 v1 记录（已被灰屏反馈否定）

目标设备为用户的 vivo X Fold5。本包沿用根工程 `project.godot` 和唯一主场景 `demo/tropical_harbor_3d/fleet_harbor.tscn`，包含港口和角色选择。桌面启动窗口仍是 2560×1440；安卓使用横屏、16:9 等比适配和 Mobile 渲染器。

2026-11-29 已生成安装包：445,637,694 字节（425.0 MiB），SHA256 `62aff29826aa68194dea9e40318c992aa2a6b2a5341fbb5b4673227070a3403e`。APK签名v2/v3、ZIP、全部285张贴图负载、ARM64库和包内交互检查通过。包内交互通过在本机加载APK资源ZIP验证，覆盖9个沿岸资产、3船、地形纹理、6角色、5视频、角色确认与航行；没有安卓真机运行证据。日志见 `.godot/android-preview/`，审计副本见 `builds/android/package-audit.json`。

## 安装与体验

安装包输出到 `builds/android/manila-preview.apk`。这是本地签名的 ARM64 调试预览包，不是应用商店发布包。安装后可离线运行，不申请网络、相机或存储权限。

手机和电脑连接同一个 Wi-Fi，扫描 `builds/android/phone-install-qr.png`，在手机浏览器下载 APK。按系统提示允许该浏览器安装应用，安装后打开「马尼拉·手机预览」。微信内不能下载时，用右上角菜单选择在浏览器打开。港口顶部「Select Character」进入选人页。

折叠屏内外屏比例不同，游戏保持 16:9，剩余区域留边。首次运行的着色器准备可能影响流畅度；具体性能和画面以真机验证为准。

## 重新打包

先正常关闭本项目 Godot 编辑器，再运行 `tools/android_preview/build.ps1`。旧编辑器若仍缓存着未启用安卓纹理的项目设置，会覆盖正在打包的纹理导入结果。默认读取 `GODOT_EXE` 和 `ANDROID_HOME`，也可通过 `-GodotExe`、`-AndroidSdk` 指定。当前本机使用 Godot 4.7.2、D:/sdk 的 Build Tools 36.0.0 和 D:/Java/jdk-24；不使用 Gradle。

导出后运行 `tools/android_preview/inspect_package.py`，检查 ARM64 库、每张导出纹理的实际负载、五段视频、地形高度数据和开发文件排除情况。检查会在缓存里生成 APK 资源 ZIP，供本机验证包内加载；这不等于安卓真机测试。首轮包因并发编辑器覆盖而缺少65张安卓纹理，已拒绝交付，详见 `.godot/android-preview/first-export-missing-textures.json`。

`export_presets.cfg` 只选择当前运行资源，额外列出动态加载的模型和地形纹理，并显式包含 `shore_relief_height.json`。新增动态资源后，应更新导出清单。研究视频、建模源、日志及打包工具不属于游戏包。

导出模板保存在 `.godot/android-preview/toolchain/android_debug.apk` 与 `android_release.apk`。来自 Godot 官方下载入口重定向的官方镜像、对应 4.7.2-stable。此次只下载压缩包前段，按官方 ZIP 目录提取两个安卓模板，核对每个条目的尺寸、CRC 和 APK 内部 ZIP 完整性；没有下载和核验整个 1.28GB 模板压缩包的 SHA256。具体证据在同目录 `template-verification.json`。换电脑时可从 Godot 官方安装完整匹配版本模板，并更新预设中的模板路径。

安卓导出需要 ETC2/ASTC 纹理，工程已启用对应导入。Godot 会自动更新相关 `.import` 元数据并保留桌面纹理格式。缓存可重建，不应手工复制旧版本纹理覆盖新缓存。

## 扫码下载服务

`tools/android_preview/serve_preview.py --bind <电脑局域网IPv4> --port 8765` 用 Python 启动专用下载服务，只提供随机路径下的下载页和 APK，不开放项目目录。二维码库位于 `.godot/android-preview/python-packages`（qrcode 8.2），Pillow 使用当前 Python 环境。二维码、服务地址和 APK 摘要写入 `builds/android/`。

服务绑定指定局域网地址，电脑关机、服务退出或 IP 改变后二维码失效；重新启动会生成新码。必要时仅为该 Python 程序的 TCP 8765 端口添加局域网入站规则。没有公网托管。

当前没有连接安卓真机；签名和打包检查不能代替手机实际运行验收。

当前下载服务绑定 `192.168.2.9:8765`。已实测下载页和APK HEAD为200、项目源路径为404。Windows规则 `Manila Android Preview Download` 已添加并核验：仅Private网络、LocalSubnet来源、该本机地址、TCP8765及对应Python程序。此规则不会发布公网地址。停止服务后可在管理员PowerShell中用 `Remove-NetFirewallRule -DisplayName 'Manila Android Preview Download'` 删除该专用规则。

本轮导出末尾有无法写入Roaming目录编辑器设置的沙箱报错，APK导出、签名和后续独立检查均通过；不要为此重装SDK。aapt旧版badging无法解析引擎写出的部分Vulkan特性属性，改用本机aapt2读取Manifest成功；aapt2仍提示未使用的themed_icon资源引用缺失，真机安装/启动尚待确认。
