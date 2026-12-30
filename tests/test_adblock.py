import json
import re
import shutil
import subprocess
import unittest
from unittest.mock import patch
from scripts import build_adblock as b


class Rules(unittest.TestCase):
    def setUp(self):
        self.module = b.TARGET.read_text(encoding="utf8")
        self.base = b.BASE.read_text(encoding="utf8")
        self.apps = json.loads(b.CONFIG.read_text(encoding="utf8"))
        self.group = {
            "shop": {
                "mode": "mitm",
                "hosts": ["shop.test"],
                "rules": [r"[Map Local] ^https://shop\.test/ads$ data-type=text data=\"{}\""],
            }
        }
        self.old = b.manifest(self.group)
        self.scripts = {"https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/demo.js": "a" * 64}

    def test_original_precedence(self):
        sections = b.split_sections(self.module)
        for name, rules in b.split_sections(self.base).items():
            self.assertEqual(rules, sections[name][: len(rules)])
        self.assertEqual(self.module.count("getOther"), self.base.count("getOther"))
        self.assertNotIn("dgstatic.jd.com,REJECT", self.module)
        self.assertNotIn("goblin.hupu.com,REJECT", self.module)
        self.assertIn("DOMAIN,ad.12306.cn,DIRECT", self.module)
        self.assertIn("edith.xiaohongshu.com", self.module)
        self.assertIn("api.m.jd.com", b.hostnames(self.module))
        self.assertIn("DOMAIN,dns.jd.com,REJECT", self.module)
        self.assertIn("IP-CIDR,101.124.19.122/32,REJECT,no-resolve", self.module)
        self.assertIn("IP-CIDR6,2402:db40:5100:1011::5/128,REJECT,no-resolve", self.module)
        self.assertIn("DOMAIN-SUFFIX,jzt.jd.com,REJECT", self.module)
        self.assertNotIn("type=cron", self.module)

    def test_smzdm_urls(self):
        paths = {
            "app-api": ["util/loading", "util/update"],
            "homepage-api": ["v3/home"],
            "haojia-api": ["home/list", "ranking_list/articles"],
            "s-api": ["sou/list_v10", "sou/filter/tags/hot_tags"],
            "haojia.m": ["detail_modul/other_modul", "detail_modul/user_related_modul"],
            "user-api": ["vip", "vip/creator_user_center", "vip/bottom_card_list"],
            "article-api": ["publish/get_bubble"],
            "qianbao": ["v1/app/home"],
        }
        for module in (self.base, self.module):
            patterns = list(b.module_patterns(module))
            for host, endpoints in paths.items():
                for port in ("", ":443"):
                    for path in endpoints:
                        url = f"https://{host}.smzdm.com{port}/{path}?v=1"
                        actions = [a for p, a in patterns if p.search(url)]
                        if path in ("v3/home", "home/list", "ranking_list/articles", "sou/list_v10"):
                            expected = "响应改写"
                        else:
                            expected = "重写" if path.endswith("other_modul") else "脚本"
                        self.assertEqual(actions, [expected], url)
            for url in ("https://user-api.smzdm.com/vip/pay", "https://app-api.smzdm.com:8443/util/loading",
                        "https://app-api.smzdm.com.example.org/util/loading"):
                self.assertFalse(any(p.search(url) for p, _ in patterns))

    def test_smzdm_feeds(self):
        rules = b.split_sections(self.module)["Body Rewrite"]

        def check(path, data, expected):
            matches = [line for line in rules if re.search(line.split()[1], "https://" + path)]
            self.assertEqual(len(matches), 1, path)
            run = self.jq_filter(matches[0].split("'", 2)[1])
            self.assertEqual(run({"data": data, "code": 0}), {"data": expected, "code": 0})
            self.assertEqual(run({"code": 500}), {"code": 500})
            self.assertEqual(run({"data": None}), {"data": None})
            self.assertEqual(run({"data": expected}), {"data": expected})

        normal = {"id": "123", "title": "无广告版", "article_tag": "优惠", "extra": None,
                  "links": ["https://dgstatic.jd.com/p"], "flags": [0, False, None]}
        ads = [{"model_type": "ads"}, {"article_tag": "广告"}, {"ad_banner_id": "56"},
               {"zz_content": {"model_type": "ads"}}, {"cell_type": 23008},
               {"cell_type": "23005"}, {"cell_type": "23024"}, {"tag": "广告"},
               {"ad_campaign_id": "198"}, {"ad_campaign_name": "汽车"}, {"cell_type": "23003"}]
        keep = [normal, {"ad_banner_id": ""}, {"model_type": "article"}, None]
        for path in ("haojia-api.smzdm.com/home/list", "haojia-api.smzdm.com/ranking_list/articles",
                     "s-api.smzdm.com/sou/list_v10", "s-api.smzdm.com:443/sou/list_v10/?q=test",
                     "homepage-api.smzdm.com/v3/home"):
            check(path, {"rows": ads + keep, "page": 2}, {"rows": keep, "page": 2})
        tools = {"cell_type": "21028", "name": "比价找券"}
        goods = {"cell_type": 39001, "title": "牛肉片", "ad_campaign_id": "0"}
        check("haojia-api.smzdm.com/home/list?v=1",
              {"banner_v2": [tools, {"cell_type": 23003, "title": "汽车"}],
               "rows": ads + [goods], "filter": ["绝对值"]},
              {"banner_v2": [tools], "rows": [goods], "filter": ["绝对值"]})
        # 模拟好价翻页，两条商品之间夹着没有顶层广告标记的异型卡片。
        berries = {"cell_type": "39001", "title": "蓝莓", "price": 79.9}
        wings = {"cell_type": 39001, "title": "鸡翅", "price": 63.9}
        insert = {"cell_type": "other", "image": "banner.jpg"}
        marked = {"cell_type": "39001", "ad_campaign_id": "123"}
        check("haojia-api.smzdm.com:443/home/list?page=2",
              {"rows": [berries, insert, marked, wings], "page": 2, "filter": ["绝对值"]},
              {"rows": [berries, wings], "page": 2, "filter": ["绝对值"]})
        # 其他布局不能套用商品白名单，删完广告后也不能因误判清空整页。
        unknown = {"cell_type": "new_layout", "title": "新品"}
        check("haojia-api.smzdm.com/home/list", {"rows": [unknown, marked]}, {"rows": [unknown]})
        check("haojia-api.smzdm.com/ranking_list/articles", {"rows": [berries, unknown]},
              {"rows": [berries, unknown]})
        check("s-api.smzdm.com/sou/list_v10", {"top_aladdin": [normal, {"ad": {"id": 1}}]},
              {"top_aladdin": [normal]})
        component = {"zz_type": "list", "zz_content": ads + keep, "pos": 3}
        check("homepage-api.smzdm.com/v3/home?page=1", {
            "component": [{"zz_type": "top_banner"}, component], "extra": None,
            "functions": [{"type": "message"}, {"type": "ad"}],
        }, {"component": [{**component, "pos": 1, "zz_content": keep}], "extra": None,
            "functions": [{"type": "message", "pos": 1}]})
        check("homepage-api.smzdm.com/v3/home", {"component": None, "rows": ads + keep},
              {"component": None, "rows": keep})

    def test_jd_upstream(self):
        sections = b.split_sections(self.module)
        api = "https://api.m.jd.com/client.action"
        for query in ("", "?functionId=start", "?client=iphone&functionId=getSplash", "?functionId=myOrderInfo"):
            matches = [line for line in sections["Script"]
                       if re.search(line.split("pattern=")[1].split(",")[0], api + query)]
            self.assertEqual(len(matches), 1)
            self.assertIn("script-path=" + b.UKIX_JD + "?v=", matches[0])
        maps = [re.compile(line.split()[0]) for line in sections["Map Local"]]
        for name in ("searchBoxWord", "stationPullService", "uniformRecommend0", "uniformRecommend6"):
            self.assertTrue(any(r.search(api + "?client=iphone&functionId=" + name) for r in maps))
        for name in ("myOrderInfo", "orderTrackBusiness", "pay", "start"):
            self.assertFalse(any(r.search(api + "?functionId=" + name) for r in maps))
        self.assertIn("functionId=getWidgetV1052 - reject", self.module)
        self.assertIn("DOMAIN,dgstatic.jd.com,DIRECT", self.module)
        self.assertNotIn("jd-adblock.js", self.module)
        self.assertNotIn("jingdong/jingdong.js", self.module)
        self.assertNotIn("api.m.jd.com", b.hostnames(self.base))
        with self.assertRaises(ValueError):
            b.jd_rules([], "[MITM]\nhostname = %APPEND% other.jd.com", ["api.m.jd.com"])

    def test_goofish_home_uses_only_jq(self):
        lines = [line for line in self.module.splitlines() if b.GOOFISH_HOME in line]
        self.assertEqual(lines, [f"http-response-jq {b.GOOFISH_HOME} '{b.GOOFISH_HOME_JQ}'"])
        for host in ("acs", "g-acs"):
            self.assertRegex(f"https://{host}.m.goofish.com/gw/mtop.taobao.idlehome.home.nextfresh/8.0", b.GOOFISH_HOME)

    def jq_filter(self, expression):
        if shutil.which("jq"):
            def apply(value):
                return json.loads(subprocess.check_output(
                    ["jq", "-c", expression], input=json.dumps(value).encode()))
        else:
            try:
                import jq
            except ImportError:
                self.skipTest("需要 jq 或 Python jq")
            program = jq.compile(expression)
            apply = lambda value: program.input_value(value).first()

        return apply

    def test_personal_sources(self):
        names = self.apps["personal"]
        stamp = b.extract_date(self.base)
        self.assertEqual(b.render_personal(names, stamp), self.base)
        with self.assertRaisesRegex(ValueError, "重复或冲突"):
            b.render_personal(names + ["hupu"], stamp)

    def test_xiaohongshu(self):
        rules = [line.split(" ", 2) for line in b.split_sections(self.module)["Body Rewrite"]
                 if "xiaohongshu" in line]
        self.assertEqual(len(rules), 7)

        def run(path, data, expected, host="edith"):
            url = f"https://{host}.xiaohongshu.com:443/api/sns/{path}?page=1"
            matches = [expr for _, pattern, expr in rules if re.match(pattern, url)]
            self.assertEqual(len(matches), 1, url)
            apply = self.jq_filter(matches[0].strip("'"))
            self.assertEqual(apply({"data": data, "code": 0}), {"data": expected, "code": 0})
            self.assertEqual(apply({"code": 500}), {"code": 500})

        note = {"type": "normal", "ads_info": {}, "card_icon": []}
        cards = [{"type": "video"}, dict(note, related_ques=["q"])]
        cards += [dict(note, **x) for x in ({"ads_info": {"id": 1}}, {"card_icon": "shop"},
                  {"note_attributes": ["goods"]}, {"has_related_goods": True}, {"model_type": "live_v2"})]
        run("v6/homefeed", cards, [note], "rec")
        run("v3/localfeed", cards, [note])
        run("v6/homefeed", {"unexpected": 1}, {"unexpected": 1})
        keep = [{"model_type": kind} for kind in ("note", "user", "topic")]
        ads = [{"model_type": "ad"}, {"ads_info": [1]}]
        run("v10/search/notes", {"items": keep + ads}, {"items": keep}, "so")
        for path in ("v4/followfeed", "v2/user/followings/followfeed"):
            run(path, {"items": keep + ads + [{"recommend_reason": "recommend_user"}]}, {"items": keep})
        run("v1/search/banner_list", [1], [])
        run("v1/system_service/config", {"splash": 1, "store": 2, "app_theme": 3}, {"store": 2, "app_theme": 3})
        run("v2/system_service/splash_config", {"ads_groups": [1]}, {"ads_groups": []})
        run("v2/note/widgets", {"generic": 1, "cooperate_binds": 2}, {"generic": 1})
        local = [line.split()[0] for line in b.split_sections(self.module)["Map Local"] if "xiaohongshu" in line]
        for path in ("www/marketing/box/trigger", "www/sns/v1/ads/resource", "edith/sns/v1/surprisebox/get_style"):
            host, suffix = path.split("/", 1)
            self.assertTrue(any(re.match(p, f"https://{host}.xiaohongshu.com/api/{suffix}") for p in local))
        for path in ("v1/search/hot_list", "v4/search/hint", "v4/search/trending", "v1/surprisebox/submit_action"):
            url = "https://edith.xiaohongshu.com/api/sns/" + path
            self.assertFalse(any(re.match(p, url) for p in local + [r[1] for r in rules]))

    def test_shopping_endpoints(self):
        patterns = list(b.module_patterns(self.module))

        def hits(url):
            return sum(bool(p.search(url)) for p, _ in patterns)

        for path in (
            "s3plus.meituan.net/v1/mss_a/waimai-alita/a.zip?sign=x",
            "s3plus.meituan.net/v1/mss_a/waimai-alita/a.zip",
            "s3plus.meituan.net/ocean-blk-index/index/blk_conf_73.json",
            "s3plus.meituan.net/ocean-blk-index/index/blk_conf_83.json",
            "wmapi.meituan.com/api/v7/openscreen", "wmapi.meituan.com/api/v7/openscreen?t=1",
            "acs.m.taobao.com/gw/mtop.fliggy.crm.screen.predict/1.0",
            "poplayer.template.alibaba.com/abc-def.json?x=1",
            "poplayer.template.alibaba.com/abc.json", "poplayer.template.alibaba.com:443/abc.json",
            "gw.alicdn.com/imgextra/i1/123/Abc-1-tps-1080-1920.jpg_1080x0q90.webp",
            "video-dsp.pddpic.com/market-dsp-video/a.mp4",
            "g-acs.m.goofish.com/gw/mtop.taobao.idlemtopsearch.search/1.0",
            "acs.m.goofish.com/gw/mtop.taobao.idle.local.near.by.corner.info/1.0",
        ):
            self.assertEqual(hits("https://" + path), 1, path)
        for path in (
            "api.m.jd.com/client.action.other", "dgstatic.jd.com/product/1",
            "wmapi.meituan.com/api/v7/order", "s3plus.meituan.net/v1/mss_a/menu/a.zip?sign=x",
            "gw.alicdn.com/imgextra/i1/123/Abc-1-tps-1080-1440.jpg_1080x0q90.webp",
            "heic.alicdn.com/imgextra/i2/123/product.jpg", "video-dsp.pddpic.com/product/a.mp4",
            "acs.m.taobao.com/gw/mtop.trade.pay/1.0", "acs.m.goofish.com/gw/mtop.taobao.idle.refund/1.0",
        ):
            self.assertEqual(hits("https://" + path), 0, path)
        for name in ("init.sms.mob.com", "sdkapi.sms.mob.com", "code.sms.mob.com", "tpns.qq.com",
                     "qzs.qq.com", "atoken.m.taobao.com", "firebaseinappmessaging.googleapis.com"):
            self.assertNotIn(name, self.module)

    def test_shopping_jq(self):
        def apply(key, value):
            lines = [line for line in b.split_sections(self.module)["Body Rewrite"]
                     if key in line.split()[1].replace("\\", "")]
            self.assertEqual(len(lines), 1, key)
            run = self.jq_filter(lines[0].split("'", 2)[1])
            self.assertEqual(run({"error": 1}), {"error": 1})
            return run(value)

        keep = [{"render": x} for x in ("orderStatusVO", "logistics", "addressInfoVO",
                                       "refund", "orderInfoVO", "pay", "unknown")]
        trade = {"data": {"components": keep + [{"render": "adBanner"}]}}
        self.assertEqual(apply("idle.trade.full.info", trade)["data"]["components"], keep)
        for name in ("idle.fun.follow.feed.list", "idlehome.home.newitem.page"):
            cards = [{"data": {"bizType": "AD"}}, {"data": {"clickParam": {"args": {"cardType": "mamaAD"}}}}]
            self.assertEqual(apply(name, {"data": {"sections": cards + keep}})["data"]["sections"], keep)
        ads = [{"data": {"item": {"main": {"exContent": item}}}} for item in (
            {"isAliMaMaAD": "true"}, {"isAliMaMaAD": True},
            {"dislikeFeedback": {"clickParam": {"args": {"bizType": "ad"}}}})]
        ads.append({"data": {"template": {"name": "idlefish_search_card_category_select"}}})
        data = {"resultList": keep + ads, "topList": [1], "resultPrefixBar": 1}
        self.assertEqual(apply("idlemtopsearch.search/", {"data": data})["data"], {"resultList": keep, "topList": []})
        self.assertEqual(apply("blk_conf_", {"ads": [1], "data": {"adList": [1], "cart": 2}}), {"data": {"cart": 2}})
        self.assertEqual(apply("poplayer.template", {"res": {"images": [1]}, "link": "x"}),
                         {"res": {"images": []}, "link": "x"})

    def test_goofish_home_filter(self):
        apply = self.jq_filter(b.GOOFISH_HOME_JQ)
        item = {"data": {"cardTypeValue": "Item"}}
        cards = [item, {"data": {"cardTypeValue": "Banner"}}]
        cards += [{"data": {**item["data"], "bizType": t}} for t in ("AD", "homepage")]
        cards += [{**item, "template": {"name": t}} for t in (
            "fish_home_yunying_card_d3", "idlefish_seafood_market", "fish_home_chat_room")]
        response = {"data": {"sections": cards, "widgetReturnDO": {}, "bannerReturnDO": {},
                             "homeTopList": [1], "page": 2}}
        self.assertEqual(apply(response), {"data": {"sections": [item], "homeTopList": [], "page": 2}})
        self.assertEqual(apply({"error": 1}), {"error": 1})
        self.assertEqual(apply({"data": {}}), {"data": {"homeTopList": []}})

    def test_selection_scope_and_no_wildcards(self):
        sample = (
            "[Rule]\n"
            "# > shop\n"
            "DOMAIN-SUFFIX,ad.shop.test,REJECT\n"
            "# > pure\n"
            "DOMAIN,track.pure.test,REJECT\n"
            "[Map Local]\n"
            "# > shop\n"
            "^https://shop\\.test/splash data-type=text data=\"{}\"\n"
            "# > pure\n"
            "^https://pure\\.test/ad data-type=text data=\"{}\"\n"
        )
        g = b.select(
            {"奶思": sample},
            {"mitm": {"shop": "shop.test"}, "domain_only": ["pure"]},
        )
        self.assertEqual(len(g["shop"]["rules"]), 2)
        self.assertEqual(g["pure"]["hosts"], [])
        self.assertEqual(g["pure"]["rules"], ["[Rule] DOMAIN,track.pure.test,REJECT"])

        locked = json.loads(b.LOCK.read_text(encoding="utf8"))
        self.assertEqual(set(locked), set(self.apps["mitm"]) | set(self.apps["domain_only"]))
        expected = set(b.hostnames(self.base))
        for entry in locked.values():
            expected.update(entry["hosts"])
        actual_hosts = b.hostnames(self.module)
        self.assertEqual(set(actual_hosts), expected)
        self.assertFalse(any("*" in h for h in actual_hosts), "MITM 不应包含通配符主机")
        self.assertNotRegex(self.module, r"abchina\.com|testflight\.apple\.com|\.ccb\.com|\.amemv\.com")

    def test_guardrails_reject_protected_hosts_templates_and_wildcards(self):
        with self.assertRaises(ValueError):
            b.validate_rule("Rule", "DOMAIN,dgstatic.jd.com,REJECT")
        with self.assertRaises(ValueError):
            b.validate_rule("URL Rewrite", r"^https://goblin\.hupu\.com/ad - reject")
        with self.assertRaises(ValueError):
            b.validate_rule(
                "Script",
                'demo = type=http-response, pattern=^https://a.test/, script-path=https://raw.githubusercontent.com/fmz200/wool_scripts/main/Scripts/a.js, argument="{{{MY}}}"',
            )
        with self.assertRaises(ValueError):
            b.select({"奶思": "[Rule]\n# > x\nDOMAIN,a.x,REJECT\n"}, {"mitm": {"x": "*.x.test"}})

    def test_regex_and_unique_script_names(self):
        names = []
        for line in self.module.splitlines():
            if line.startswith("URL-REGEX,"):
                self.assertEqual(line.count(","), 2)
                re.compile(line.split(",")[1].strip('"'))
            elif "script-path=" in line:
                names.append(line.split(" = ")[0])
                pat = re.search(r"pattern=(.*?),\s*script-path=", line)[1]
                self.assertNotIn(",", pat)
                re.compile(pat)
            elif line.startswith("http-response"):
                re.compile(line.split()[1])
            elif line.startswith("^"):
                re.compile(line.split()[0])
        self.assertEqual(len(names), len(set(names)))

    def test_change_and_script_hash_gate(self):
        self.assertFalse(b.review(self.group, self.old, self.scripts, self.scripts))

        # 规则或主机变化必须阻断
        self.group["shop"]["hosts"].append("other.test")
        self.assertTrue(b.review(self.group, self.old, self.scripts, self.scripts))
        self.group["shop"]["hosts"].pop()

        self.group["shop"]["rules"].append("[Rule] DOMAIN,new.shop.test,REJECT")
        self.assertTrue(b.review(self.group, self.old, self.scripts, self.scripts))
        self.group["shop"]["rules"].pop()

        # 远程脚本 SHA-256 变化必须触发阻断报错
        changed_scripts = {next(iter(self.scripts)): "b" * 64}
        issues = b.review(self.group, self.old, changed_scripts, self.scripts)
        self.assertTrue(any("脚本指纹变化" in item for item in issues))

    def test_download_failure_never_publishes(self):
        with patch.object(b, "download", side_effect=OSError), patch.object(b, "write") as write:
            with self.assertRaises(OSError):
                b.build()
            write.assert_not_called()

    def test_conflicting_actions_with_base_and_upstream(self):
        conflict_base = {
            "jd": {
                "mode": "domain_only",
                "hosts": [],
                "rules": ["[Rule] DOMAIN,dgstatic.jd.com,REJECT"],
            }
        }
        with self.assertRaises(ValueError):
            b.render(self.base, conflict_base)

        self.group["shop"]["rules"].append(r"[Map Local] ^https://shop\.test/ads$ data-type=tiny-gif")
        with self.assertRaises(ValueError):
            b.render(self.base, self.group)

    def test_adrules_domainset_and_domain_checks(self):
        domains = b.parse_adrules("# Update: 2026-12-17\n+.goblin.hupu.com\n+.ad.12306.cn\nDOMAIN-SUFFIX,legacy.test\n")
        self.assertEqual(domains, {"goblin.hupu.com", "ad.12306.cn", "legacy.test"})

        rows = {h: status for h, _, status, _ in b.domain_checks(self.module, domains)}
        self.assertIn("显式直连", rows["goblin.hupu.com"])
        self.assertIn("显式直连", rows["ad.12306.cn"])

        without_direct = self.module.replace("DOMAIN,goblin.hupu.com,DIRECT\n", "")
        self.assertIn("需核查", next(b.domain_checks(without_direct, {"goblin.hupu.com"}))[2])

    def test_report_shows_script_diff_and_keeps_published(self):
        self.assertEqual(b.source_date("#!date=2026-12-12 23:23:38"), "2026-12-12 23:23:38")
        self.assertEqual(b.source_date("# t.me/example2021"), "未声明")
        old_scripts = json.loads(b.SCRIPT_LOCK.read_text(encoding="utf8"))
        new_scripts = dict(old_scripts)
        first = next(iter(new_scripts))
        new_scripts[first] = "0" * 64
        text = b.report(
            self.group,
            self.old,
            dict.fromkeys(b.SOURCES, ""),
            set(),
            ["脚本指纹变化 demo.js"],
            None,
            self.module,
            new_scripts,
            old_scripts,
            True,
        )
        self.assertIn("脚本基线差异 1 项", text)
        self.assertIn("保留上次发布版", text)
        self.assertIn("000000000000", text)

    def test_all_modules_have_synced_top_timestamp(self):
        modules = sorted((b.ROOT / "modules").glob("*.sgmodule"))
        self.assertGreaterEqual(len(modules), 3)
        for mod in modules:
            text = mod.read_text(encoding="utf8")
            date = b.extract_date(text)
            self.assertIsNotNone(date, f"{mod.name} 缺少顶部 #!date=YYYY-MM-DD HH:MM")
            desc = re.search(r"^#!desc=(.+)$", text, re.M)
            self.assertIsNotNone(desc, f"{mod.name} 缺少 #!desc=")
            self.assertIn(f"（更新：{date}）", desc[1], f"{mod.name} 的 #!desc 与 #!date 时间不一致")

        # 内容未变化时 strip_date 应完全相等，确保不会因时间戳变化产生空提交
        a = b.render(self.base, self.group, updated_at="2026-12-17 09:00")
        c = b.render(self.base, self.group, updated_at="2026-12-18 05:23")
        self.assertEqual(b.strip_date(a), b.strip_date(c))
