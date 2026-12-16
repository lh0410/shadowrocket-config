# walter 去广告检查报告

已通过构建检查。规则匹配不代表手机实际拦截成功。


## 来源

- [开屏](https://ddgksf2013.top/rewrite/StartUpAds.conf)
- [高德](https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/AmapAds.conf)
- [闲鱼](https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/GoofishAds.conf)
- [微信](https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/Applet.conf)
- [小红书](https://ddgksf2013.top/rewrite/XiaoHongShuBlockVideo.conf)
- [奶思](https://raw.githubusercontent.com/fmz200/wool_scripts/main/Shadowrocket/module/blockAds.srmodule)
- [聚合](https://raw.githubusercontent.com/ithtelab/sr-adblock/release/module/ads-all.srmodule)
- [blackmatrix7](https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/script/startup/startup.sgmodule)
- [AdRules](https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules.list)

## 范围

本次检查 35 个分组，含 100 条去重前规则。合并后共 93 个解密主机名条目。
保留原个人去广告模块。跳过墨鱼虎扑 goblin 拦截，京东 CDN 继续直连。不引入手机银行、TestFlight 改区和未选 App 的开屏规则。四个专项按原模块保留共享域名。

## 主配置域名冲突检查

- goblin.hupu.com 命中 AdRules 后缀 goblin.hupu.com，请检查放行顺序。
- ad.12306.cn 命中 AdRules 后缀 ad.12306.cn，请检查放行顺序。
- dsp-x.jd.com 命中 AdRules 后缀 dsp-x.jd.com，请检查放行顺序。
- otheve.beacon.qq.com 命中 AdRules 后缀 beacon.qq.com，请检查放行顺序。
- ma-adx.ctrip.com 命中 AdRules 后缀 ma-adx.ctrip.com，请检查放行顺序。
- gorgon.youdao.com 命中 AdRules 后缀 gorgon.youdao.com，请检查放行顺序。

## 接口比对

仅归一化协议、点和斜杠转义。按相同 URL 表达式列出动作，不把同路径当作脚本等价。聚合库可能复用奶思等来源，不重复计票。空白表示没有同表达式记录。

| 分组 | 规则数 | 奶思 | sr-adblock | blackmatrix7 |
|---|---:|---:|---:|---:|
| 高德 | 19 | 0 | 0 | 0 |
| 闲鱼 | 15 | 0 | 0 | 0 |
| 微信 | 5 | 1 | 1 | 0 |
| 小红书 | 1 | 0 | 0 | 0 |
| 12306 | 2 | 1 | 1 | 0 |
| douban | 2 | 1 | 1 | 0 |
| didichuxing | 2 | 2 | 2 | 0 |
| didachuxing | 2 | 0 | 0 | 0 |
| elema | 4 | 1 | 1 | 0 |
| echongdian | 2 | 1 | 1 | 0 |
| feizhu | 2 | 0 | 0 | 0 |
| hema | 2 | 0 | 0 | 0 |
| hupu | 4 | 2 | 2 | 0 |
| jingdong[invalid] | 3 | 1 | 1 | 0 |
| kfc | 3 | 0 | 0 | 0 |
| kuake | 1 | 1 | 1 | 0 |
| MeiTuan | 4 | 1 | 1 | 0 |
| MeiTuanWaiMai | 3 | 0 | 0 | 0 |
| maidanglao | 1 | 0 | 0 | 0 |
| mijia | 1 | 0 | 0 | 0 |
| pinduoduo | 1 | 1 | 1 | 0 |
| QuNaEr | 2 | 2 | 2 | 0 |
| shanmu | 1 | 0 | 0 | 0 |
| shenmezhidemai | 1 | 0 | 0 | 0 |
| spotify | 1 | 0 | 0 | 0 |
| TengXunShouJiGuanJia | 1 | 0 | 0 | 0 |
| tongchenglvxing | 1 | 0 | 0 | 0 |
| taobao | 1 | 0 | 0 | 0 |
| tianmao | 1 | 0 | 0 | 0 |
| weipinhui | 4 | 2 | 2 | 0 |
| WeChat | 2 | 0 | 0 | 0 |
| XieCheng | 1 | 1 | 1 | 0 |
| yitao | 1 | 0 | 0 | 0 |
| youdaocidian | 2 | 1 | 1 | 0 |
| zhongguoliantong | 2 | 2 | 2 | 0 |

### 同接口的动作对照

| 分组 | 地址 | 墨鱼 | 奶思 | 聚合 | blackmatrix7 |
|---|---|---|---|---|---|
| 微信 | wx.mygolbs.com/WxBusServer/ApiData.do | script-response-body | JS | JS |  |
| 12306 | ad.12306.cn/ad/ser/getAdList | script-analyze-echo-response | JS | JS |  |
| douban | api.douban.com/b.*/common_ads\?.* | reject-200 | 拦截 | 拦截 |  |
| didichuxing | res.xiaojukeji.com/resapi/activity/mget | reject-200 | JS, 拦截 | JS, 拦截 |  |
| didichuxing | res.xiaojukeji.com/resapi/activity/get(Ruled｜Preload｜PasMultiNotices) | reject-200 | 拦截 | 拦截 |  |
| elema | elemecdn.com/.+/sitemap | reject-200 | 拦截 | 拦截 |  |
| echongdian | cdn-evone-ceph.echargenet.com/gw-emas-cdn/63c4e3b558bb610008969f89 | reject-200 | 拦截 | 拦截 |  |
| hupu | i\d.hoopchina.com.cn/blogfile//d+//d+/BbsImg.(?＜=(big.(png｜jpg)))$ | reject-img | 拦截 | 拦截 |  |
| hupu | i1.hoopchina.com.cn/blogfile/.+_\d{3}x\d{4} | reject-img | 拦截 | 拦截 |  |
| jingdong[invalid] | (bdsp-x｜dsp-x).jd.com/adx/ | reject-200 | 拦截 | 拦截 |  |
| kuake | open-cms-api.(uc｜quark).cn/open-cms | script-response-body | JS | JS |  |
| MeiTuan | (s3plus｜flowplus).meituan.net/v\d/\w+/linglong/\w+.(gif｜jpg｜mp4) | reject-200 | 拦截 | 拦截 |  |
| pinduoduo | api.(pinduoduo｜yangkeduo).com/api/cappuccino/splash | reject-200 | 拦截 | 拦截 |  |
| QuNaEr | homefront.qunar.com/front/splash/ad | reject-200 | 拦截 | 拦截 |  |
| QuNaEr | client.qunar.com/pitcher-proxy\?qrt=p_splashAd | reject-200 | 拦截 | 拦截 |  |
| weipinhui | mapi.appvipshop.com/vips-mobile/rest/activity/advertisement/get | reject-200 | 拦截 | 拦截 |  |
| weipinhui | mapi.appvipshop.com/vips-mobile/rest/iosAdInfo/report | reject-200 | 拦截 | 拦截 |  |
| XieCheng | ma-adx.ctrip.com/_ma.gif | reject-200 | 拦截 | 拦截 |  |
| youdaocidian | cdke.youdao.com/course3/recommend/dict/startup | reject-200 | 拦截 | 拦截 |  |
| zhongguoliantong | m.client.10010.com/mobileService/(activity｜customer)/(accountListData｜get_client_adv｜get_startadv) | reject-200 | 拦截 | 拦截 |  |
| zhongguoliantong | m.client.10010.com/uniAdmsInterface/(getHomePageAd｜getWelcomeAd) | reject-200 | 拦截 | 拦截 |  |

## 其他来源的候选接口

仅列已选具体主机上的疑似广告地址，可能与正则规则重叠，不自动启用。

- 奶思、聚合  acs.m.goofish.com/gw/mtop.taobao.idlecommerce.splash.ads
- 奶思、聚合  acs.m.taobao.com/gw/mtop.alibaba.advertisementservice.getadv
- 奶思、聚合  acs.m.taobao.com/gw/mtop.alimama.etao.config.query/.+?etao_advertise
- 奶思、聚合  acs.m.taobao.com/gw/mtop.etao.noah.query/.+tao_splash
- 奶思、聚合  acs.m.taobao.com/gw/mtop.film.mtopadvertiseapi.(queryadvertise｜queryloadingbanner)/
- 奶思、聚合  acs.m.taobao.com/gw/mtop.film.mtopadvertiseapi.queryadvertise
- 奶思、聚合  amap-aos-info-nogw.amap.com/ws/aos/alimama/splash_screen_rt
- 奶思、聚合  api.mcd.cn/bff/portal/home/splash
- 奶思、聚合  awg.enmonster.com/apa/(advert/demand/home/poster｜index/advert/skin)
- 奶思、聚合  guide-acs.m.taobao.com/gw/mtop.taobao.(cloudvideo.video.query｜wireless.home.splash.awesome.get)
- 奶思、聚合  m5.amap.com/ws/shield/dsp/app/startup/init\?
