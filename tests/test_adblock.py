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
        self.assertNotIn("api.m.jd.com", b.hostnames(self.module))
        self.assertNotIn("DOMAIN,dns.jd.com,REJECT", self.module)
        self.assertNotIn("101.124.19.122", self.module)
        self.assertIn("DOMAIN-SUFFIX,jzt.jd.com,REJECT", self.module)
        self.assertNotIn("type=cron", self.module)

    def test_goofish_home_uses_only_jq(self):
        lines = [line for line in self.module.splitlines() if b.GOOFISH_HOME in line]
        self.assertEqual(lines, [f"http-response-jq {b.GOOFISH_HOME} '{b.GOOFISH_HOME_JQ}'"])
        for host in ("acs", "g-acs"):
            self.assertRegex(f"https://{host}.m.goofish.com/gw/mtop.taobao.idlehome.home.nextfresh/8.0", b.GOOFISH_HOME)

    def test_goofish_home_filter(self):
        if shutil.which("jq"):
            def apply(value):
                return json.loads(subprocess.check_output(
                    ["jq", "-c", b.GOOFISH_HOME_JQ], input=json.dumps(value).encode()))
        else:
            try:
                import jq
            except ImportError:
                self.skipTest("需要 jq 或 Python jq")
            program = jq.compile(b.GOOFISH_HOME_JQ)
            apply = lambda value: program.input_value(value).first()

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
