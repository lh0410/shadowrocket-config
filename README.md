# shadowrocket-config

个人 Shadowrocket 主配置、模块和脚本。凭据及运行状态保存在手机本地。

## 极简主配置

[主配置原始链接](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/Shadowrocket.conf) · [walter去广告模块](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/modules/adblock.sgmodule)

白名单分流模式（国内直连、App Store / iCloud 单独直连、国外全走当前选中节点），配置 `*testflight.apple.com = server:8.8.4.4`，不设冗余策略组，适合少量节点直接手动切换。内置 `AdRules` 轻量域名去广告并开启 HTTPS 解密；`walter去广告` 保持作为独立模块启用（需位于墨鱼去开屏等第三方模块之前，确保虎扑放行与脚本优先命中不白屏）。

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
- 原 modules/adblock.sgmodule 继续作为个人规则基线并优先生效。合并版保留墨鱼四个专项的完整分组（包括微信小程序共享站点、闲鱼 AMDC）。小红书依据截图使用屏蔽首页和本地视频版，未加入其他增强脚本。分组的域名可能覆盖多个服务，不能据此判断每个请求的来源 App。
- 仅开屏源按 [应用分组及解密域名](config/apps.json) 筛选。名单来自提供的截图，不能自动感知手机装卸。跳过混入的其他应用、银行证券、TestFlight 改区、墨鱼的虎扑 goblin 规则。主配置 AdRules、私人直连和签到不由构建器修改。
- 作者与规则地址见报告。转换时保留原脚本链接、动作和 jq 表达式，调整参数分隔符及闲鱼搜索边界，去重同接口同动作。远程 JS 随原作者更新，构建检查链接可用性，未锁定脚本内容。真机效果以当前版本为准。

### 构建与维护

每天北京时间 05:23 计划执行，支持手动运行。主分支中构建器、工作流和输入变更也触发检查。仅在文件内容变化时提交。

使用 Python 3.12 标准库运行 `python scripts/build_adblock.py`。本地下载缓存位于 .private，可用 `--offline` 重放。更改 apps.json 时，键对应墨鱼开屏的原始分组标记，值为允许解密的主机名。先查看报告和上游差异，确认后在本地运行 `python scripts/build_adblock.py --offline --approve`，核对 git diff 并一并提交 config/approved.json、模块及报告。工作流不会使用 --approve。

原有规则删除、变更、重排或新增域名时保留发布版并报告。仅自动接受原组已有精确主机上、路径明确且同接口得到奶思或 blackmatrix7 拦截记录支持的新增墨鱼 reject-200。sr-adblock 仅参考，不作为独立票。脚本、复杂表达式及其他新规则需审核。下载、解析或测试失败时不发布，错误见 Actions 日志，仓库中的报告仍是上次结果。

测试命令为 `python -m unittest discover -s tests -p 'test_*.py'` 和 `node --test tests/*.test.cjs`。

### 如何读检查报告

- 在 Actions 运行摘要查看本次检查时间、触发事件和上次成功时间。仓库报告展示来源文件自己声明的时间，不用下载时间替代。离线重放显示“缓存”，发布前请重新联网生成。
- 已批准但被上游标记 invalid 的分组保留原有行为，新增规则必须人工核对。域名表检查 AdRules 后缀和模块中的直连、拦截与脚本。未展开通配符，实际顺序以手机日志为准。
- 具体候选地址会与当前模块进行 HTTPS 抽样匹配。复杂表达式保留待审。接口列按归一化表达式计数，模块列按去重后的归属计数。sr-adblock 只作对照。
- config/script-sha256.json 保存脚本 URL 和标准化文本的 SHA-256。指纹变化会持续提示，需人工核对源码后更新对应基线。此告警不会锁定远程 JS 或改变手机脚本下载。
