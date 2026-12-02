---
title: "Notebook常见问题"
canonical_url: "https://www.modelscope.cn/docs/faq/notebooks"
md_url: "https://www.modelscope.cn/docs/faq/notebooks.md"
---

Source: https://www.modelscope.cn/docs/faq/notebooks

---
本文整理了ModelScope Notebook使用过程中遇到的常见问题，希望能够通过此文档为您解答使用过程中的疑惑。

### Q：授权失败，请重新尝试
![image.png](https://resouces.modelscope.cn/document/docdata/2026-11-19_15-34-CN-d79a89dd-9f1f-4238-b00b-c5dc70a93559/dist/faq/notebooks/_resources/a.png)<br />若您在绑定阿里云账号的时候出现了“授权失败，请重新尝试”的错误，是因为在授权的时候授权信息不完整导致，需要全部勾选后才能正常授权。可尝试重新绑定，并在授权的时候勾选上全部选项。<br />![image.png](https://resouces.modelscope.cn/document/docdata/2026-11-19_15-34-CN-d79a89dd-9f1f-4238-b00b-c5dc70a93559/dist/faq/notebooks/_resources/b.png)

### Q：您还未绑定阿里云账号，无法使用，请授权后重试
若您在使用Notebook的时候出现了“您还未绑定阿里云账号，无法使用，请授权后重试”的错误，是因为还未绑定阿里云账号。可在**个人中心 > 我的Notebook **里根据提示绑定阿里云账号后再打开Notebook。<br />![image.png](https://resouces.modelscope.cn/document/docdata/2026-11-19_15-34-CN-d79a89dd-9f1f-4238-b00b-c5dc70a93559/dist/faq/notebooks/_resources/c.png)

### Q：当前阿里云账号与关联账号不一致，请使用关联的阿里云账号登录后重试
![image.png](https://resouces.modelscope.cn/document/docdata/2026-11-19_15-34-CN-d79a89dd-9f1f-4238-b00b-c5dc70a93559/dist/faq/notebooks/_resources/d.png)<br />若您在使用Notebook的时候出现了“当前阿里云账号与关联账号不一致，请使用关联的阿里云账号登录后重试”的错误，是因为当前登录的阿里云账号与ModelScope初次绑定时的阿里云账号不一致导致。<br />已关联绑定的阿里云账号可以在**个人中心 > 我的Notebook **查看，需要保持一致才可正常打开Notebook<br />![image.png](https://resouces.modelscope.cn/document/docdata/2026-11-19_15-34-CN-d79a89dd-9f1f-4238-b00b-c5dc70a93559/dist/faq/notebooks/_resources/e.png)
### Q：该阿里云账号已绑定过ModelScope账号，请重新尝试
若您在授权绑定阿里云账号的时候出现“该阿里云账号已绑定过ModelScope账号，请重新尝试”的错误提示，说明该阿里云账号已经被绑定过ModelScope账号，可更换另外的阿里云账号后重试。 换绑和解绑操作当前版本中暂不支持，敬请期待。
### Q：请使用阿里云主账号进行关联
若您在授权绑定阿里云账号的时候出现“请使用阿里云主账号进行关联”的错误提示，说明当前绑定的账号不是主账号，ModelScope要求绑定的阿里云账号为阿里云主账号，请切换为阿里云主账号后重试。

### Q：打开实例时间较长怎么办？
由于机器资源需要排队，且每个实例需要预装ModelScope官方镜像，通常实例打开时间在2分钟内，请您耐心等待。若等待时间较长，请您加入**ModelScope开发者联盟钉钉交流群**联系管理员进行解决。
<br />钉钉扫码加入开发者联盟群：

<img width="228" src="https://modelscope-docs-dev.oss-cn-hangzhou.aliyuncs.com/static/dingding.png">

### Q：实例单次启动时间超过了4小时，实例关闭了怎么办？
为了避免资源浪费，系统设置了4个小时的静默关闭。若实例单次启动的运行时间将超过4小时，请提前保存pynb文件，并确保其他数据文件已按照[Notebook功能介绍](https://www.modelscope.cn/docs/notebook/intro)里的说明，保存到持久化存储，然后回到**个人控制台 > 我的Notebook**内重新启动实例，继续开发。

### Q：GPU免费额度用完了怎么办？
请参照[免费资源额度用尽的处理](https://www.modelscope.cn/docs/notebook/intro#%E5%85%8D%E8%B4%B9%E8%B5%84%E6%BA%90%E9%A2%9D%E5%BA%A6%E7%94%A8%E5%B0%BD%E7%9A%84%E5%A4%84%E7%90%86) 的文档。

### Q：实例启动、关闭过程中报错了怎么办？
请留意页面内的错误码，加入**ModelScope开发者联盟钉钉交流群**，提供以下信息至群内管理员：

- 用户名
- 错误类型和错误码
- 启动的实例类型：CPU或GPU
- 实例的URL

提交错误信息后，我们将由专人跟进您的问题并解决，感谢您的反馈和支持。钉钉扫码反馈问题

<img width="228" src="https://modelscope-docs-dev.oss-cn-hangzhou.aliyuncs.com/static/dingding.png">


### Q：不小心关闭了Notebook页面，实例是否会关闭？
如果您打开这个实例的时长不超过4小时，并且idle时间不超过1个小时，您创建的实例不会关闭。您可以回到**个人控制台 > 我的Notebook**点击**查看notebook**按钮，重新打开实例界面。<br />当然，若您不再使用Notebook功能了，强烈建议您手动关闭实例避免资源的无效浪费。<br />![image.png](https://resouces.modelscope.cn/document/docdata/2026-11-19_15-34-CN-d79a89dd-9f1f-4238-b00b-c5dc70a93559/dist/faq/notebooks/_resources/h.png)

### Q：我在Notebook里新下载的依赖包以及保存的文件，关闭实例并再启动后是否还会保留？
由于官方镜像需要维护，您每次打开实例后，新下载的依赖包仅在此次实例启动过程中有效。您关闭实例并重新启动实例后，您已下载的依赖包将自动清除，需要重新下载。如有需要持久化保存的数据，请按照[Notebook功能介绍](https://www.modelscope.cn/docs/notebook/intro)里的说明，保存到持久化存储。

### Q：GPU资源如何消耗计时的？
GPU的资源从实例启动后开始计时，关闭后自动停止。所以若不再使用Notebook功能，请务必关闭实例，避免免费额度的消耗，以及资源的浪费。

### Q：若我的存储文件超过了限额会怎么办？
若您的存储超过限额，则无法继续写入将会有报错提示。若您有更大的云端存储需求，建议前往阿里云控制台购买付费的Notebook实例。

### Q：目前Notebook是否支持挂载自己的NAS？ 
当前商业化的Notebook可以自己挂载NAS。平台免费提供试用的notebook上不支持挂载您自己云账号下的NAS。

### Q：其他问题或者对ModelScope社区的建议
ModelScope旨在打造下一代开源的模型即服务共享平台，为广大AI开发者提供灵活、易用、低成本的一站式模型服务产品。我们期待能够听到更多开发者的声音，无论您是算法的初学者，还是业界大牛精英。您可以加入我们的钉钉交流群(44837352)，反馈您的宝贵建议和问题。
<img width="228" src="https://modelscope-docs-dev.oss-cn-hangzhou.aliyuncs.com/static/dingding.png">

