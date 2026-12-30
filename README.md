# shadowrocket-config

个人 Shadowrocket 主配置、模块和脚本。凭据及运行状态保存在手机本地。

## 极简主配置

[主配置原始链接](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/Shadowrocket.conf) · [walter去广告模块](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/modules/adblock.sgmodule)

Apple 和国内列表内的域名直连。`GEOIP,CN,DIRECT,no-resolve` 只判断已有 IP，不为匹配该规则主动解析域名。未匹配的域名走当前选中节点，可能包括部分国内站点。默认 DNS 使用阿里和腾讯 DoH，TestFlight 保留单独的普通 DNS 设置 `*testflight.apple.com = server:8.8.4.4`。

内置 `AdRules` 域名集（`DOMAIN-SET`）轻量去广告并开启 HTTPS 解密；`walter去广告` 保持作为个人基线独立存在（若同时使用其他去广告模块，需置于首位确保虎扑放行、京东 CDN 直连、小红书过滤视频及 12306 直连例外优先生效）。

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

## 每日精选合并版

[订阅 walter 去广告（精选合并）](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/modules/walter-merged.sgmodule) · [查看检查报告](adblock-report.md) · [查看自动任务](https://github.com/lh0410/shadowrocket-config/actions/workflows/adblock.yml)

- 先添加合并版，停用原 walter去广告、墨鱼去开屏 2.0、高德、闲鱼、微信小程序和小红书专项，再启用合并版。旧模块可保留用于回退。不要同时开启两套。保留本地证书固定、walter个人配置及 WeatherKit 等独立模块。
- 构建器按 config/apps.json 的 personal 顺序读取 rules/ 下的同名 .sgmodule 片段，合并解密主机和规则。模块说明来自 rules/header.txt。请修改源片段，构建后提交两份生成文件，勿直接编辑 modules/adblock.sgmodule 或 modules/walter-merged.sgmodule。原个人订阅仍优先生效（内置什么值得买、虎扑无广告 JSON、小红书首页/本地流纯图文及开屏、搜索、关注和详情净化、Zoom Earth 手机网页底部去广告（仅解密 zoom.earth）、京东 CDN 直连与 12306 直连例外）。
- 上游以奶思（`fmz200/wool_scripts`）原生 Shadowrocket 模块为唯一主基线，按 [高频应用清单](config/apps.json) 分层精选：`mitm` 仅覆盖高频主力 App 且严禁通配符域名（数量见检查报告）；`domain_only` 仅提取不触发 HTTPS 解密的纯域名广告拦截（如京东、美团、网易云音乐）。自动跳过金融/支付/证券类应用、模板占位符脚本及已知脏规则，并强制保护 `dgstatic.jd.com` 与 `goblin.hupu.com`。
- 主配置使用 `AdRules` 的 `DOMAIN-SET`（`adrules_domainset.txt`）零解密拦截通用广告域名，构建器同步校验模块主机与 AdRules 的交集。

### 构建与维护

每天北京时间 05:23 计划执行，支持手动运行。主分支中构建器、个人脚本、工作流和输入变更也触发检查。仅在文件内容变化时提交。

小红书接口参考 [Reukix/ukix](https://github.com/Reukix/ukix/blob/main/Script/Xiaohongshu.sgmodule)，使用本地 JQ 和 Map Local，保留搜索热榜、提示词、主题和商城，图片、视频、笔记实况和评论实况的保存由本仓库的 [独立脚本](scripts/xiaohongshu-adblock.js) 处理。媒体 ID 与完整播放链接仅缓存在设备上，最多 80 条，30 分钟后不再使用，下次写入时清理。仅在匹配对应资源时替换保存地址，服务器未返回原始资源或水印已嵌入画面时无法保证去除。

### 购物类专项与京东可选模块

接口参考 [Reukix/ukix](https://github.com/Reukix/ukix/tree/main/Script) 的 JD、Taobao、FuckADS、meituan 和 FleaMarket。订阅地址保持不变，无需叠加上述第三方模块。

- 闲鱼补充首页、关注、社区、新品、同城、交易详情等接口。搜索 JQ 继承原脚本的广告标识、模板过滤及顶部清理，同时识别反馈字段中的广告标记。上游原搜索规则继续参与审核，生成时只执行一次。
- 淘宝补充飞猪开屏、活动配置及两台 CDN 上的部分竖屏图片规格。美团补充开屏与带参数的营销 ZIP，其他编号的配置只清理广告字段。拼多多仅新增营销视频目录。公共规则只补充 6 个精确广告域名。
- 默认不解密京东主接口，继续保留京东 CDN 直连及 HTTPDNS。历史上解密主接口曾伴随订单页卡顿。仅需要额外净化时，发布后可单独添加 [京东增强](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/modules/jd-enhanced.sgmodule)，不要加入 personal。只匹配 URL 中明确标识的开屏、首页请求，不处理仅在 POST 正文中指明的接口。没有 Base64 编解码能力时保留编码响应。出现订单页卡顿请停用该可选模块。
- 首次更新后建议实机检查值得买跳京东、闲鱼搜索和订单售后、淘宝商品图片、美团点餐及拼多多商品视频。离线检查本仓库脚本时使用工作区文件，联网构建仍校验远程脚本。

使用 Python 3.12 标准库运行 `python scripts/build_adblock.py`。本地下载缓存位于 `.private`，可用 `--offline` 重放。更改 `config/apps.json` 时，`mitm` 键对应奶思原生模块中的 `# > 应用名`、值为允许解密的精确主机名；`domain_only` 为只取纯域名拦截的分组列表。先查看报告和上游差异，确认后在本地运行 `python scripts/build_adblock.py --offline --approve`，核对 `git diff` 并一并提交 `config/approved.json`、`config/script-sha256.json`、模块及报告。工作流不会使用 `--approve`。

任何分组、主机名、规则增删改排，**或任意已启用远程脚本的 SHA-256 指纹变化**，均会阻断自动发布（返回退出码 2 使 Actions 报错提醒），保留上次已发布版本并生成差异报告。下载、解析或测试失败时不发布，错误见 Actions 日志。

测试命令为 `python -m unittest discover -s tests -p 'test_*.py'` 和 `node --test tests/*.test.cjs`。

### 如何读检查报告

- 在 Actions 运行摘要查看本次检查时间、触发事件和上次成功时间。仓库报告展示来源文件自己声明的时间，不用下载时间替代。离线重放显示“缓存”，发布前请重新联网生成。
- 域名表检查模块主机与 AdRules `DOMAIN-SET` 的交集，验证显式直连例外是否完好、有无未放行脚本域被域名拦截抢先。
- `config/script-sha256.json` 保存所有已启用远程脚本的 URL 和标准化文本 SHA-256。指纹一有变化即触发 CI 报错并阻断发布，需人工核对源码后本地 `--approve` 更新基线。
