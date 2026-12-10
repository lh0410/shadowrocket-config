# shadowrocket-config

个人 Shadowrocket 主配置、模块和脚本。凭据及运行状态保存在手机本地。

## 极简主配置

[主配置原始链接](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/Shadowrocket.conf)

白名单分流模式（国内直连、App Store / iCloud 单独直连、国外全走当前选中节点），配置 `*testflight.apple.com = server:8.8.4.4`，不设冗余策略组，适合少量节点直接手动切换。已内置 `walter去广告`（虎扑/什么值得买/穿山甲/欢效）与 `AdRules` 轻量域名去广告，并开启 HTTPS 解密以兼容墨鱼去开屏和签到模块（启用本主配置后，可关闭单独的 `walter去广告` 模块避免重复执行）。

## walter个人配置

[个人模块原始链接](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/modules/beiwaitan.sgmodule)

已有订阅可直接更新。九号和北外滩国客中心各使用一个脚本，由小火箭分别在匹配请求和定时时间触发。

## 九号出行

[使用说明](ninebot-guide.md)

自动提取签到请求中的 Authorization 和设备 ID；每天北京时间 11:00–12:00 内随机选择一分钟签到，当天计划保持不变，完成后跳过，窗口外不补签。登录过期时通知重新获取参数。

## 北外滩国客中心

[使用说明](beiwaitan-guide.md) · [模块原始链接](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/modules/beiwaitan.sgmodule)

在 Shadowrocket「配置 → 模块」中添加模块链接，启用 HTTPS 解密，并停用旧的同类任务。模块自动加载远程脚本，无需复制本地 JS 文件。

每天北京时间 11–12 点随机执行，每次提交前查询接口连续天数。满 7 天停一天，断签后按新周期计算。停签日请勿在小程序或其他设备签到。Token 过期时通知重新登录小程序并获取。

仓库仅包含通用配置和脚本，不包含 Token、抓包记录或证书。
