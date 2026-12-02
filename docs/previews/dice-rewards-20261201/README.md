2026-12-01 投骰结果反馈

骰盘下方的货物名称和加号步数已移除。每颗骰子落定后，实际货物图标短促弹出，沿加速曲线飞向对应的顶部船栏。船栏在抵达时轻弹、短亮，显示 JADE、SILK、GINSENG 或 NUTMEG 与本次步数，辅标为 STEPS。

研究实际查看了两段公开视频的连续帧。

- Royal Match 的目标信封从棋盘向左上 Target 错峰收取，到达时目标格短亮并改变数量。可定位 4.1–4.6 秒、5.45–5.95 秒。采用了明确的来源与去向，以及到达后更新数字的顺序。[视频](https://www.youtube.com/watch?v=c-HIQrFIN8o)
- Kingdom Rush 在 182.4–183.0 秒领取宝箱，单枚金币向上弹出、淡出，同时顶部金币由 1000 变为 1150。采用了简短的图标反馈。该片段的金币在原地上浮，视频中的红圈属于剪辑标记。[视频](https://www.youtube.com/watch?v=fYKtSb7sPTQ)
- Funovus 的开发者文章讨论了 Royal Match 的来源到容器动效如何传达获取与消耗。[原文](https://www.funovus.com/blogs/royal-match-dominates-match-3-what-can-all-designers-learn/)

观察依据为抽帧，参考声音未作评价。抽帧保存在本机 C 盘临时目录 manila-reward-refs。

图标复用已有四种货物模型渲染为透明图集，丝绸在该次渲染中使用规则蓝色。动画由投骰时间轴驱动，暂停同步冻结。外面板固定保留本航程三种货物，帆布盘只投在航船。本轮刚到港船依然收到此次投骰结果，飞行反馈消费原先取值。

根主场景鼠标输入与 754 项逻辑检查通过，含真实落定/投递时序、一次投递、暂停、尺寸变化、中断清理、刚到港、布面及朝上牙数。Forward+ 录像得到 Jade 3、Silk 5、Ginseng 2。桌面 Mobile 三骰为 Nutmeg 1、Silk 4、Jade 6，双骰为 Silk 1、Jade 4，单骰为 Jade 1。实际画面总计 66 项检查通过。首次逻辑检查在旧靠泊过渡尚未结束时切换测试情景，修正夹具等待正常靠泊后通过。

harbor-rewards.mp4 是根主场景视口与游戏音频的 7 秒实录，1280×720、30fps、210 帧，完整解码与音轨峰值检查通过。录像以固定帧率离线输出，不能作为实时帧率基准。received.jpg 为三骰全收取，two-at-sea.jpg 与 nutmeg-received.jpg 为桌面 Mobile 实际截图。APK 更新待下次打包。
