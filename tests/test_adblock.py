import json
import re
import unittest
from unittest.mock import patch
from scripts import build_adblock as b


class Rules(unittest.TestCase):
    def setUp(self):
        self.module = b.TARGET.read_text(encoding="utf8")
        self.base = b.BASE.read_text(encoding="utf8")
        self.apps = json.loads(b.CONFIG.read_text(encoding="utf8"))
        self.group = {"shop": {"hosts": ["shop.test"], "rules": [r"^https://shop\.test/ads$ url reject-200"]}}
        self.old = b.manifest(self.group)
        self.refs = {k: {} for k in ("奶思", "黑白", "聚合")}

    def test_original_precedence(self):
        sections = b.split_base(self.module)
        for name, rules in b.split_base(self.base).items():
            self.assertEqual(rules, sections[name][:len(rules)])
        self.assertEqual(self.module.count("getOther"), self.base.count("getOther"))
        self.assertNotIn("dgstatic.jd.com,REJECT", self.module)
        self.assertNotIn("type=cron", self.module)

    def test_selection_and_scope(self):
        text = "# > shop\n^https://shop.test/ad url reject\n# > unwanted\nnot a rule\n"
        g = b.select({"开屏": text}, {"startup": {"shop": "shop.test"}, "special": []})
        self.assertEqual(len(g["shop"]["rules"]), 1)
        locked = json.loads(b.LOCK.read_text(encoding="utf8"))
        self.assertEqual(set(locked), set(self.apps["special"]) | set(self.apps["startup"]))
        expected = set(b.hostnames(self.base))
        for entry in locked.values():
            expected.update(entry["hosts"])
        self.assertEqual(set(b.hostnames(self.module)), expected)
        self.assertNotRegex(self.module, r"abchina\.com|testflight\.apple\.com|\.ccb\.com|\.amemv\.com")

    def test_specials(self):
        if "小红书" in self.apps["special"]:
            self.assertIn('(homefeed|localfeed)', self.module)
            self.assertIn('select(.type == "normal")', self.module)
        if "闲鱼" in self.apps["special"]:
            self.assertIn("idle.user.strategy.list", self.module)
            self.assertIn("idlemtopsearch.search.discover", self.module)
        if "高德" in self.apps["special"]:
            self.assertIn("card-service-route-plan", self.module)
        if "微信" in self.apps["special"]:
            self.assertEqual(self.module.count("getappmsgad"), 1)
            self.assertIn("zhangshanggongjiao.js", self.module)

    def test_regex_and_names(self):
        names = []
        for line in self.module.splitlines():
            if line.startswith("URL-REGEX,"):
                self.assertEqual(line.count(","), 2)
                re.compile(line.split(",")[1])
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

    def test_change_gate(self):
        self.assertFalse(b.review(self.group, self.old, self.refs))
        self.group["shop"]["hosts"].append("other.test")
        self.assertTrue(b.review(self.group, self.old, self.refs))
        self.group["shop"]["hosts"].pop()
        self.group["shop"]["rules"].clear()
        self.assertTrue(b.review(self.group, self.old, self.refs))

    def test_new_endpoint_needs_primary_reference(self):
        line = r"^https://shop\.test/new/splash$ url reject-200"
        self.group["shop"]["rules"].append(line)
        self.refs["聚合"]["shop.test/new/splash$"] = {"拦截"}
        self.assertTrue(b.review(self.group, self.old, self.refs))
        self.refs["奶思"].update(self.refs["聚合"])
        self.assertFalse(b.review(self.group, self.old, self.refs))
        self.refs["黑白"]["shop.test/new/splash$"] = {"JS"}
        self.assertTrue(b.review(self.group, self.old, self.refs))

    def test_download_failure_never_publishes(self):
        with patch.object(b, "download", side_effect=OSError), patch.object(b, "write") as write:
            with self.assertRaises(OSError):
                b.build()
            write.assert_not_called()

    def test_conflicting_actions(self):
        self.group["shop"]["rules"].append(r"^https://shop\.test/ads$ url reject")
        with self.assertRaises(ValueError):
            b.render(self.base, self.group)
