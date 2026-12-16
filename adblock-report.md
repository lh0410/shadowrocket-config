# Walter 去广告检查报告

**构建通过，模块内容未变化**

上游标记失效 1 组 · 需核查域名 0 个 · 脚本基线差异 0 项 · 候选接口 8 条

本次输入 35 组，共 100 条去重前规则。模块含 93 个 MITM 条目，其中 7 个含通配符。

[最近执行记录及时间](https://github.com/lh0410/shadowrocket-config/actions/workflows/adblock.yml) · 静态检查不代表手机实际命中。

## 需要留意

- **京东（上游标记失效）** jingdong[invalid] 由上游标记，涉及 3 条输入。已有规则保留，新增不自动纳入。
  - `^https?:\/\/api\.m\.jd\.com\/client\.action\?functionId=(start|queryMaterialAdverts)`
  - `^https?:\/\/(bdsp-x|dsp-x)\.jd\.com\/adx\/`
  - `^https?:\/\/api\.m\.jd\.com\/client\.action\?functionId=(hotWords|hotSearchTerms)`

## 与已批准规则相比

规则指纹、顺序及各组主机列表未变化。

## AdRules 域名重叠

检查具体主机与 DOMAIN-SUFFIX 的交集。通配符未展开。直连例外和重复拦截无需一律放行。

| 主机 | 命中后缀 | 模块动作 | 判断 |
|---|---|---|---|
| ad.12306.cn | ad.12306.cn | DIRECT、脚本 | 显式直连，保留例外 |
| dsp-x.jd.com | dsp-x.jd.com | REJECT-200 | 拦截重叠，范围或响应可能不同 |
| goblin.hupu.com | goblin.hupu.com | DIRECT、REJECT-200、脚本 | 显式直连，保留例外 |
| gorgon.youdao.com | gorgon.youdao.com | REJECT-200 | 拦截重叠，范围或响应可能不同 |
| ma-adx.ctrip.com | ma-adx.ctrip.com | REJECT-200 | 拦截重叠，范围或响应可能不同 |
| optimus-ads.amap.com | optimus-ads.amap.com | DIRECT | 显式直连，保留例外 |
| otheve.beacon.qq.com | beacon.qq.com | REJECT-200 | 拦截重叠，范围或响应可能不同 |

## 候选接口，未自动启用

| 地址或表达式 | 来源 | 本地动作 |
|---|---|---|
| acs.m.taobao.com/gw/mtop.alibaba.advertisementservice.getadv | fmz200、sr-adblock | 待核对 |
| acs.m.taobao.com/gw/mtop.alimama.etao.config.query/.+?etao_advertise | fmz200、sr-adblock | 待核对 |
| acs.m.taobao.com/gw/mtop.etao.noah.query/.+tao_splash | fmz200、sr-adblock | 待核对 |
| acs.m.taobao.com/gw/mtop.film.mtopadvertiseapi.(queryadvertise｜queryloadingbanner)/ | fmz200、sr-adblock | 待核对 |
| acs.m.taobao.com/gw/mtop.film.mtopadvertiseapi.queryadvertise | fmz200、sr-adblock | 待核对 |
| awg.enmonster.com/apa/(advert/demand/home/poster｜index/advert/skin) | fmz200、sr-adblock | 待核对 |
| guide-acs.m.taobao.com/gw/mtop.taobao.(cloudvideo.video.query｜wireless.home.splash.awesome.get) | fmz200、sr-adblock | 待核对 |
| m5.amap.com/ws/shield/dsp/app/startup/init\? | fmz200、sr-adblock | 待核对 |

## 已有规则命中 HTTPS 样例

| 地址或表达式 | 来源 | 本地动作 |
|---|---|---|
| acs.m.goofish.com/gw/mtop.taobao.idlecommerce.splash.ads | fmz200、sr-adblock | REJECT-200 |
| amap-aos-info-nogw.amap.com/ws/aos/alimama/splash_screen_rt | fmz200、sr-adblock | REJECT-200 |
| api.mcd.cn/bff/portal/home/splash | fmz200、sr-adblock | REJECT-200 |

仅用具体地址测试，复杂正则留待人工核对。样例命中无法证明所有路径或响应等价。

## 分组与来源对照

输入按墨鱼分组计算，模块列按去重后归属统计，不含个人基线。审核未通过时模块列取旧版。后三列按归一化接口表达式统计，0 仅表示未找到相同写法。sr-adblock 可能转载其他来源，不计独立票。

| 分组 | 输入 | 模块 | 接口 | fmz200 | sr-adblock | blackmatrix7 |
|---|---:|---:|---:|---:|---:|---:|
| 高德 | 19 | 19 | 18 | 0 | 0 | 0 |
| 闲鱼 | 15 | 15 | 14 | 0 | 0 | 0 |
| 微信 | 5 | 5 | 5 | 1 | 1 | 0 |
| 小红书 | 1 | 1 | 1 | 0 | 0 | 0 |
| 12306 | 2 | 2 | 1 | 1 | 1 | 0 |
| douban | 2 | 2 | 2 | 1 | 1 | 0 |
| didichuxing | 2 | 2 | 2 | 2 | 2 | 0 |
| didachuxing | 2 | 2 | 1 | 0 | 0 | 0 |
| elema | 4 | 4 | 4 | 1 | 1 | 0 |
| echongdian | 2 | 2 | 2 | 1 | 1 | 0 |
| feizhu | 2 | 2 | 2 | 0 | 0 | 0 |
| hema | 2 | 2 | 2 | 0 | 0 | 0 |
| hupu | 4 | 4 | 4 | 2 | 2 | 0 |
| 京东（上游标记失效） | 3 | 3 | 3 | 1 | 1 | 0 |
| kfc | 3 | 3 | 3 | 0 | 0 | 0 |
| kuake | 1 | 1 | 1 | 1 | 1 | 0 |
| MeiTuan | 4 | 4 | 4 | 1 | 1 | 0 |
| MeiTuanWaiMai | 3 | 3 | 3 | 0 | 0 | 0 |
| maidanglao | 1 | 1 | 1 | 0 | 0 | 0 |
| mijia | 1 | 1 | 1 | 0 | 0 | 0 |
| pinduoduo | 1 | 1 | 1 | 1 | 1 | 0 |
| QuNaEr | 2 | 2 | 2 | 2 | 2 | 0 |
| shanmu | 1 | 1 | 1 | 0 | 0 | 0 |
| shenmezhidemai | 1 | 1 | 1 | 0 | 0 | 0 |
| spotify | 1 | 1 | 1 | 0 | 0 | 0 |
| TengXunShouJiGuanJia | 1 | 1 | 1 | 0 | 0 | 0 |
| tongchenglvxing | 1 | 1 | 1 | 0 | 0 | 0 |
| taobao | 1 | 1 | 1 | 0 | 0 | 0 |
| tianmao | 1 | 1 | 1 | 0 | 0 | 0 |
| weipinhui | 4 | 3 | 3 | 2 | 2 | 0 |
| WeChat | 2 | 1 | 2 | 0 | 0 | 0 |
| XieCheng | 1 | 1 | 1 | 1 | 1 | 0 |
| yitao | 1 | 1 | 1 | 0 | 0 | 0 |
| youdaocidian | 2 | 2 | 2 | 1 | 1 | 0 |
| zhongguoliantong | 2 | 2 | 2 | 2 | 2 | 0 |

<details><summary>同接口动作明细</summary>

| 分组 | 地址 | 墨鱼 | fmz200 | sr-adblock | blackmatrix7 |
|---|---|---|---|---|---|
| 微信 | wx.mygolbs.com/WxBusServer/ApiData.do | script-response-body | JS | JS | — |
| 12306 | ad.12306.cn/ad/ser/getAdList | script-analyze-echo-response | JS | JS | — |
| douban | api.douban.com/b.*/common_ads\?.* | reject-200 | 拦截 | 拦截 | — |
| didichuxing | res.xiaojukeji.com/resapi/activity/mget | reject-200 | JS, 拦截 | JS, 拦截 | — |
| didichuxing | res.xiaojukeji.com/resapi/activity/get(Ruled｜Preload｜PasMultiNotices) | reject-200 | 拦截 | 拦截 | — |
| elema | elemecdn.com/.+/sitemap | reject-200 | 拦截 | 拦截 | — |
| echongdian | cdn-evone-ceph.echargenet.com/gw-emas-cdn/63c4e3b558bb610008969f89 | reject-200 | 拦截 | 拦截 | — |
| hupu | i\d.hoopchina.com.cn/blogfile//d+//d+/BbsImg.(?＜=(big.(png｜jpg)))$ | reject-img | 拦截 | 拦截 | — |
| hupu | i1.hoopchina.com.cn/blogfile/.+_\d{3}x\d{4} | reject-img | 拦截 | 拦截 | — |
| 京东（上游标记失效） | (bdsp-x｜dsp-x).jd.com/adx/ | reject-200 | 拦截 | 拦截 | — |
| kuake | open-cms-api.(uc｜quark).cn/open-cms | script-response-body | JS | JS | — |
| MeiTuan | (s3plus｜flowplus).meituan.net/v\d/\w+/linglong/\w+.(gif｜jpg｜mp4) | reject-200 | 拦截 | 拦截 | — |
| pinduoduo | api.(pinduoduo｜yangkeduo).com/api/cappuccino/splash | reject-200 | 拦截 | 拦截 | — |
| QuNaEr | homefront.qunar.com/front/splash/ad | reject-200 | 拦截 | 拦截 | — |
| QuNaEr | client.qunar.com/pitcher-proxy\?qrt=p_splashAd | reject-200 | 拦截 | 拦截 | — |
| weipinhui | mapi.appvipshop.com/vips-mobile/rest/activity/advertisement/get | reject-200 | 拦截 | 拦截 | — |
| weipinhui | mapi.appvipshop.com/vips-mobile/rest/iosAdInfo/report | reject-200 | 拦截 | 拦截 | — |
| XieCheng | ma-adx.ctrip.com/_ma.gif | reject-200 | 拦截 | 拦截 | — |
| youdaocidian | cdke.youdao.com/course3/recommend/dict/startup | reject-200 | 拦截 | 拦截 | — |
| zhongguoliantong | m.client.10010.com/mobileService/(activity｜customer)/(accountListData｜get_client_adv｜get_startadv) | reject-200 | 拦截 | 拦截 | — |
| zhongguoliantong | m.client.10010.com/uniAdmsInterface/(getHomePageAd｜getWelcomeAd) | reject-200 | 拦截 | 拦截 | — |

</details>

## 来源与脚本

| 来源 | 文件标注时间 | 读取状态 |
|---|---|---|
| [开屏](https://ddgksf2013.top/rewrite/StartUpAds.conf) | 2026-08-29 | 下载成功 |
| [高德](https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/AmapAds.conf) | 2025-12-06 | 下载成功 |
| [闲鱼](https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/GoofishAds.conf) | 2025-09-06 | 下载成功 |
| [微信](https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/Applet.conf) | 2023-09-13 | 下载成功 |
| [小红书](https://ddgksf2013.top/rewrite/XiaoHongShuBlockVideo.conf) | 2026-04-18 | 下载成功 |
| [fmz200](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Shadowrocket/module/blockAds.srmodule) | 2026-12-12 23:23:38 | 下载成功 |
| [sr-adblock](https://raw.githubusercontent.com/ithtelab/sr-adblock/release/module/ads-all.srmodule) | 2026-10-06 | 下载成功 |
| [blackmatrix7](https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/script/startup/startup.sgmodule) | 未声明 | 下载成功 |
| [AdRules](https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules.list) | 2026-12-16 13:29:01 | 下载成功 |

检查 11 个脚本。指纹基于换行标准化后的文本，基线只用于告警，未锁定手机端下载内容。

<details><summary>脚本 SHA-256 前 12 位</summary>

- [quark.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/master/quark.js) a80632f4308d
- [12306.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/12306.js) 4723bc223683
- [amap.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/amap.js) 936aaaf97cf6
- [amdc.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/amdc.js) 8217f2150f8d
- [applet.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/applet.js) 0e2ffdd010b7
- [jd_json.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/jd_json.js) 07973f97d8ae
- [smzdm_json.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/smzdm_json.js) cbcabf770447
- [zhangshanggongjiao.js](https://raw.githubusercontent.com/ddgksf2013/Scripts/refs/heads/master/zhangshanggongjiao.js) 0a2ebfbf41ed
- [Smzdm.js](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/smzdm/Smzdm.js) 611b9fa8cb10
- [smzdm_ads.js](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/smzdm/smzdm_ads.js) 8e8b27474b27
- [hupu-adblock.js?v=20261210-0938](https://raw.githubusercontent.com/lh0410/shadowrocket-config/main/scripts/hupu-adblock.js?v=20261210-0938) 6ae8bba092d2

</details>
