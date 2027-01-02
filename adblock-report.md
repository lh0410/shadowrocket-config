# Walter 去广告检查报告

**审核未通过，保留上次发布版**

待审核项 4 项 · 需核查域名 0 个 · 脚本基线差异 2 项

本次上游精选 12 个高频 MITM 分组 + 2 个零 MITM 纯域名分组（另含个人规则），共 154 条上游输入规则。合并模块共含 48 个 MITM 主机，其中 0 个通配符。

[最近执行记录及时间](https://github.com/lh0410/shadowrocket-config/actions/workflows/adblock.yml) · 静态检查不代表手机实际命中。

## 需要留意

- 京东 已批准规则被移除、替换或重排（移除 1 条）
- 京东 新规则待审核 01d4e1144fc2 [Script] jd-adblock = type=http-response, pattern=(?i)^https:\/\/api\.m\.jd\.com(?::443)?\/client\.action(?:\?｜$), script-path=https://raw.githubusercontent.com
- 脚本指纹变化 jd.js?v=a8c2ac0c50f1: a8c2ac0c50f1 → 无，请核对源码
- 脚本指纹变化 jd.js?v=e906aa1f9ccd: 无 → e906aa1f9ccd，请核对源码

## 与已批准规则相比

- 京东 新增或修改 [Script] jd-adblock = type=http-response, pattern=(?i)^https:\/\/api\.m\.jd\.com(?::443)?\/client\.action(?:\?｜$), script-path=https://raw.githubusercontent.com
- 京东 移除或替换旧规则 22323469cdf4

## AdRules 域名重叠

检查具体主机与 AdRules DOMAIN-SET 的交集。直连例外和纯拦截重叠无需一律放行。

| 主机 | 命中后缀 | 模块动作 | 判断 |
|---|---|---|---|
| ad.12306.cn | ad.12306.cn | DIRECT、脚本 | 显式直连，保留例外 |
| goblin.hupu.com | goblin.hupu.com | DIRECT、脚本 | 显式直连，保留例外 |

## 精选分组明细

仅统计上游精选输入；个人基线（按 config/apps.json 的 personal 顺序合并）始终位于模块顶部优先生效。

| 分组 | 模式 | MITM 域名数 | 输入规则 | 模块保留 | 分区构成 |
|---|---|---:|---:|---:|---|
| 高德地图 | MITM | 2 | 14 | 12 | Rule:11 / URL Rewrite:2 / Map Local:1 |
| 微信公众号 | MITM | 1 | 2 | 2 | Body Rewrite:1 / Map Local:1 |
| 闲鱼 | MITM | 2 | 24 | 23 | Rule:2 / URL Rewrite:1 / Body Rewrite:9 / Map Local:6 / Script:6 |
| 淘宝 | MITM | 3 | 43 | 40 | Rule:32 / Map Local:9 / Script:2 |
| 盒马 | MITM | 2 | 7 | 7 | URL Rewrite:1 / Map Local:5 / Script:1 |
| 拼多多 | MITM | 3 | 3 | 3 | URL Rewrite:1 / Body Rewrite:1 / Map Local:1 |
| 美团 & 美团外卖 | MITM | 4 | 7 | 7 | Map Local:7 |
| 米家 | MITM | 1 | 3 | 3 | Rule:1 / Map Local:2 |
| 滴滴出行 | MITM | 7 | 11 | 11 | Map Local:1 / Script:10 |
| 中国联通 | MITM | 2 | 5 | 5 | Rule:1 / Map Local:4 |
| 12306 | MITM | 1 | 1 | 1 | Script:1 |
| 京东 | MITM | 1 | 19 | 19 | Rule:16 / URL Rewrite:1 / Map Local:1 / Script:1 |
| 美团 | 纯域名 | 0 | 10 | 10 | Rule:10 |
| 网易云音乐 | 纯域名 | 0 | 5 | 5 | Rule:5 |

## 来源与脚本

| 来源 | 文件标注时间 | 读取状态 |
|---|---|---|
| [ukix 京东](https://raw.githubusercontent.com/Reukix/ukix/main/Script/JD.sgmodule) | 2027-01-02 | 下载成功 |
| [奶思](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Shadowrocket/module/blockAds.srmodule) | 2026-12-27 17:03:55 | 下载成功 |
| [AdRules](https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules_domainset.txt) | 2027-01-02 07:07:21 | 下载成功 |

共校验 10 个远程脚本的 SHA-256 指纹（换行标准化后文本）。任意指纹变化都会阻断自动发布并报错提醒，需人工核对源码后更新基线。

<details><summary>脚本 SHA-256 前 12 位</summary>

- [jd.js?v=e906aa1f9ccd](https://raw.githubusercontent.com/Reukix/ukix/refs/heads/main/js/adblock/jd.js?v=e906aa1f9ccd) `e906aa1f9ccd`
- [didiAds.js](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/didi/didiAds.js) `c4f17a8ca8b2`
- [myBlockAds.js](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/myBlockAds.js) `4cf621004248`
- [Smzdm.js](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/smzdm/Smzdm.js) `611b9fa8cb10`
- [smzdm_ads.js](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/smzdm/smzdm_ads.js) `8e8b27474b27`
- [goofish.js](https://raw.githubusercontent.com/ishowshu/qx/refs/heads/main/script/goofish.js) `d76d0a65d975`
- [12306.js](https://raw.githubusercontent.com/kokoryh/Script/master/js/12306.js) `676fe9278429`
- [hupu-adblock.js?v=20261229-1721](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/scripts/hupu-adblock.js?v=20261229-1721) `dd233d951fc6`
- [xiaohongshu-adblock.js?v=20261230-1100](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/scripts/xiaohongshu-adblock.js?v=20261230-1100) `d7cf6a636c38`
- [freshippo.js](https://raw.githubusercontent.com/zirawell/R-Store/main/Res/Scripts/AntiAd/freshippo.js) `55a130b6c1ec`

</details>
