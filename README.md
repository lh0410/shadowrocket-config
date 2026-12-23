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
- 原 modules/adblock.sgmodule 继续作为个人规则基线并优先生效（内置什么值得买、虎扑无广告 JSON、小红书首页/本地流视频过滤、Zoom Earth 手机网页底部去广告（仅解密 zoom.earth）、京东 CDN 直连与 12306 直连例外）。
- 上游以奶思（`fmz200/wool_scripts`）原生 Shadowrocket 模块为唯一主基线，按 [高频应用清单](config/apps.json) 分层精选：`mitm` 仅覆盖高频主力 App 且严禁通配符域名（含个人规则共 38 个精确主机）；`domain_only` 仅提取不触发 HTTPS 解密的纯域名广告拦截（如京东、美团、网易云音乐）。自动跳过金融/支付/证券类应用、模板占位符脚本及已知脏规则，并强制保护 `dgstatic.jd.com` 与 `goblin.hupu.com`。
- 主配置使用 `AdRules` 的 `DOMAIN-SET`（`adrules_domainset.txt`）零解密拦截通用广告域名，构建器同步校验模块主机与 AdRules 的交集。

### 构建与维护

每天北京时间 05:23 计划执行，支持手动运行。主分支中构建器、个人脚本、工作流和输入变更也触发检查。仅在文件内容变化时提交。

使用 Python 3.12 标准库运行 `python scripts/build_adblock.py`。本地下载缓存位于 `.private`，可用 `--offline` 重放。更改 `config/apps.json` 时，`mitm` 键对应奶思原生模块中的 `# > 应用名`、值为允许解密的精确主机名；`domain_only` 为只取纯域名拦截的分组列表。先查看报告和上游差异，确认后在本地运行 `python scripts/build_adblock.py --offline --approve`，核对 `git diff` 并一并提交 `config/approved.json`、`config/script-sha256.json`、模块及报告。工作流不会使用 `--approve`。

任何分组、主机名、规则增删改排，**或任意已启用远程脚本的 SHA-256 指纹变化**，均会阻断自动发布（返回退出码 2 使 Actions 报错提醒），保留上次已发布版本并生成差异报告。下载、解析或测试失败时不发布，错误见 Actions 日志。

测试命令为 `python -m unittest discover -s tests -p 'test_*.py'` 和 `node --test tests/*.test.cjs`。

### 如何读检查报告

- 在 Actions 运行摘要查看本次检查时间、触发事件和上次成功时间。仓库报告展示来源文件自己声明的时间，不用下载时间替代。离线重放显示“缓存”，发布前请重新联网生成。
- 域名表检查模块主机与 AdRules `DOMAIN-SET` 的交集，验证显式直连例外是否完好、有无未放行脚本域被域名拦截抢先。
- `config/script-sha256.json` 保存所有已启用远程脚本的 URL 和标准化文本 SHA-256。指纹一有变化即触发 CI 报错并阻断发布，需人工核对源码后本地 `--approve` 更新基线。
