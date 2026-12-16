"""Compile selected QX sources into one Shadowrocket module. Never execute upstream JS."""
import argparse
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/apps.json"
BASE = ROOT / "modules/adblock.sgmodule"
TARGET = ROOT / "modules/walter-merged.sgmodule"
REPORT = ROOT / "adblock-report.md"
LOCK = ROOT / "config/approved.json"
RAW = "https://raw.githubusercontent.com/"
MO = RAW + "ddgksf2013/Rewrite/master/AdBlock/"
SOURCES = {
    "开屏": "https://ddgksf2013.top/rewrite/StartUpAds.conf",
    "高德": MO + "AmapAds.conf",
    "闲鱼": MO + "GoofishAds.conf",
    "微信": MO + "Applet.conf",
    "小红书": "https://ddgksf2013.top/rewrite/XiaoHongShuBlockVideo.conf",
    "奶思": RAW + "fmz200/wool_scripts/main/Shadowrocket/module/blockAds.srmodule",
    "聚合": RAW + "ithtelab/sr-adblock/release/module/ads-all.srmodule",
    "黑白": RAW + "blackmatrix7/ios_rule_script/master/script/startup/startup.sgmodule",
    "AdRules": RAW + "Cats-Team/AdRules/main/adrules.list",
}
SPECIAL = ("高德", "闲鱼", "微信", "小红书")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def fetch(url, cache=None, offline=False):
    path = cache / digest(url) if cache else None
    if offline:
        return path.read_text(encoding="utf8")
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Shadowrocket/2.2.66"}), timeout=25) as resp:
                if not resp.url.startswith("https://"):
                    raise ValueError("下载发生不安全跳转")
                data = resp.read(10_000_001)
            if not 100 <= len(data) <= 10_000_000:
                raise ValueError("长度异常")
            text = data.decode("utf-8-sig").replace("\r\n", "\n")
            if text.lstrip().startswith("<") or "\x00" in text:
                raise ValueError("返回网页或二进制")
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode())
            return text
        except (OSError, ValueError) as exc:
            if attempt == 2:
                raise ValueError(f"{url} 下载失败 {exc}") from exc
            time.sleep(2 ** attempt)


def download(cache, offline):
    def get(key):
        return fetch(SOURCES[key], cache, offline)
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(SOURCES, pool.map(get, SOURCES)))


# The startup list contains adjacent apps under the same heading.
SKIP = {
    "hupu": ("goblin",),   # native JSON from the personal script takes precedence
    "elema": ("elecfans",),
    "MeiTuan": ("peisongapi",),
    "spotify": ("musical",),
    "XieCheng": ("baidu",),
}


def hostnames(text):
    return list(dict.fromkeys(h.strip() for line in text.splitlines()
                if line.startswith("hostname = ") for h in line.split("=", 1)[1].replace("%APPEND%", "").split(",")
                if h.strip()))


def select(data, apps):
    groups = {}
    for name in apps["special"]:
        if name not in SPECIAL:
            raise ValueError(name)
        groups[name] = {"hosts": hostnames(data[name]), "rules": []}
    for tag, hosts in apps["startup"].items():
        groups[tag] = {"hosts": hosts.split(), "rules": []}
    for name in [*apps["special"], "开屏"]:
        tag = name
        for raw in data[name].splitlines():
            line = raw.strip()
            if name == "开屏" and line.startswith("# > "):
                tag = line[4:].strip()
            if name == "开屏" and tag not in apps["startup"]:
                continue
            if not line or line.startswith(("#", ";", "//", "hostname =", "[")):
                continue
            if any(word in line for word in SKIP.get(tag, ())):
                continue
            groups[tag]["rules"].append(line)
    for key, group in groups.items():
        if not group["rules"] or not group["hosts"]:
            raise ValueError(f"{key} 缺少规则或域名")
        if not all(re.fullmatch(r"[\w*-]+(?:\.[\w-]+)+", h) for h in group["hosts"]):
            raise ValueError(f"{key} 非法域名")
    return groups


def norm(pattern):
    return re.sub(r"^\^?https?\??://", "", pattern.replace("(http|https)", "https?").replace("\\/", "/").replace("\\.", "."))


def convert(line):
    if line.startswith(("host,", "host-suffix,")):
        kind, host, policy = map(str.strip, line.split(","))
        if policy not in ("direct", "reject") or not re.fullmatch(r"[\w.-]+", host):
            raise ValueError(line)
        return "Rule", ("DOMAIN" if kind == "host" else "DOMAIN-SUFFIX") + f",{host},{policy.upper()}"
    pattern, action = line.split(" url ", 1)
    # Avoid comma-separated parameter parsing splitting the AMDC pattern.
    pattern = pattern.replace(r"(\.[a-zA-Z0-9_-]+){1,4}", r"\.[a-zA-Z0-9_-]+" + r"(?:\.[a-zA-Z0-9_-]+)?" * 3)
    pattern = pattern.replace("[a-zA-Z]{2,}", "[a-zA-Z][a-zA-Z]+")
    if pattern.endswith("idlemtopsearch.search"):
        pattern += r"(?:/|\?|$)"
    re.compile(pattern)
    if action == "reject-200":
        pattern = pattern.replace(r"\d{3,4}", r"\d\d\d\d?")
        if "," in pattern:
            raise ValueError("URL-REGEX comma")
        return "Rule", f"URL-REGEX,{pattern},REJECT-200"
    if action == "reject":
        return "URL Rewrite", pattern + " - reject"
    if action in ("reject-img", "reject-dict"):
        body = "data-type=tiny-gif" if action == "reject-img" else 'data-type=text data="{}" header="Content-Type:application/json"'
        return "Map Local", f"{pattern} {body}"
    if action.startswith("jsonjq-response-body '") and action.endswith("'"):
        return "Body Rewrite", "http-response-jq " + pattern + " " + action.split(" ", 1)[1]
    if action.startswith("response-body "):
        old, new = action[14:].split(" response-body ")
        return "Body Rewrite", f"http-response {pattern} {old} {new}"
    kind, url = action.split(" ", 1)
    if "," in pattern:
        raise ValueError("Script pattern contains comma")
    direction = {"script-response-body": "response", "script-analyze-echo-response": "request"}[kind]
    if not re.fullmatch(r"https://raw\.githubusercontent\.com/ddgksf2013/Scripts/(refs/heads/)?master/[\w.-]+\.js", url):
        raise ValueError("非预期脚本 " + url)
    return "Script", f"type=http-{direction}, pattern={pattern}, script-path={url}, requires-body=true, timeout=10"


def split_base(text):
    sections = {}
    for line in text.splitlines():
        if line.startswith("["):
            section = line[1:-1]
            sections[section] = []
        elif line.strip() and not line.startswith(("#", "hostname =")):
            sections[section].append(line)
    return sections


def render(base, groups):
    sections = split_base(base)
    hosts = dict.fromkeys(hostnames(base))
    seen = {}
    for name, group in groups.items():
        hosts.update(dict.fromkeys(group["hosts"]))
        for line in group["rules"]:
            key = norm(line.split(" url ")[0]) if " url " in line else line.rsplit(",", 1)[0].strip()
            section, rule = convert(line)
            if key in seen:
                if seen[key] != line.split(" url ")[-1]:
                    raise ValueError(f"同接口响应冲突 {name} {key}")
                continue
            seen[key] = line.split(" url ")[-1]
            if section == "Script":
                rule = f"{name}_{digest(rule)[:10]} = {rule}"
            sections.setdefault(section, []).extend([f"# {name}", rule])
    out = ["#!name=walter去广告（精选合并）", "#!desc=个人规则优先，启用前停用旧版、墨鱼去开屏和已合并的专项模块。",
           "# 自动生成，来源及署名见 adblock-report.md。墨鱼 @ddgksf2013、奶思 fmz200、怎么肥事、lh0410。",
           "# 什么值得买规则沿用 GPL-3.0，见 licenses/fmz200-wool_scripts-GPL-3.0.txt。"]
    for section in ("Rule", "URL Rewrite", "Map Local", "Body Rewrite", "Script"):
        if sections.get(section):
            out.extend(["", f"[{section}]", *sections[section]])
    out.extend(["", "[MITM]", "hostname = %APPEND% " + ", ".join(hosts)])
    return "\n".join(out) + "\n"


def evidence(text):
    """Compare endpoint signatures, keeping action types distinct."""
    records = {}
    for line in text.splitlines():
        if line.startswith(("#", ";")):
            continue
        match = re.search(r"(?:^|pattern=|^http-response(?:-jq)? )(\^?https?[^,\s]+)", line)
        if not match:
            continue
        key = norm(match[1])
        if "script-path=" in line:
            action = "JS"
        elif "reject-200" in line.lower():
            action = "200"
        elif "reject" in line or "data-type=" in line:
            action = "拦截"
        else:
            action = "改写"
        records.setdefault(key, set()).add(action)
    return records


def check_sources(data):
    refs = {k: evidence(data[k]) for k in ("奶思", "聚合", "黑白")}
    if any(len(refs[k]) < n for k, n in zip(refs, (300, 300, 3))):
        raise ValueError("对照源格式异常")
    domains = set(re.findall(r"^DOMAIN-SUFFIX,([^\s,]+)", data["AdRules"], re.M))
    if len(domains) < 10000 or data["开屏"].count("# > ") < 100:
        raise ValueError("域名列表或开屏列表异常")
    return refs, domains


def manifest(groups):
    return {k: {"hosts": v["hosts"].copy(), "rules": [digest(l) for l in v["rules"]]}
            for k, v in groups.items()}


def safe_add(name, line, hosts, refs):
    # Only literal ad paths on previously approved exact hosts, with corroboration.
    # JS, wildcard hosts, altered responses and sr-adblock-only matches never pass.
    if name in SPECIAL or not line.endswith(" url reject-200"):
        return False
    path = line.split(" url ")[0].replace("\\/", "/").replace("\\.", ".")
    m = re.fullmatch(r"\^https\??://([\w.-]+)/([\w/-]+)\$", path)
    raw_host = line.replace("\\/", "/").split("://", 1)[-1]
    if not m or not raw_host.startswith(m[1].replace(".", "\\.") + "/") or m[1] not in hosts or not {"ads", "advertisement", "splash"} & set(m[2].split("/")):
        return False
    key = norm(path)
    actions = [refs[k][key] for k in ("奶思", "黑白") if key in refs[k]]
    return bool(actions) and all(a in ({"200"}, {"拦截"}) for a in actions)


def review(groups, old, refs):
    problems = []
    for name in sorted(set(groups) ^ set(old)):
        problems.append(f"{name} 分组变化")
    for name, group in groups.items():
        if name not in old:
            continue
        accepted = old[name]["rules"]
        if group["hosts"] != old[name]["hosts"]:
            problems.append(f"{name} 域名变化")
        current = [digest(line) for line in group["rules"]]
        if [h for h in current if h in accepted] != accepted:
            problems.append(f"{name} 已用规则删除、变更或顺序变化")
        for line in group["rules"]:
            if digest(line) not in accepted and not safe_add(name, line, group["hosts"], refs):
                problems.append(f"{name} 新规则待审核 {digest(line)[:12]} {line[:180]}")
    return problems


def clean(s):
    return s.replace("|", "｜").replace("<", "＜").replace(">", "＞").replace(chr(96), "'").replace("@", "＠")


def report(groups, base, refs, domains, problems, candidate, changes):
    out = ["# walter 去广告检查报告", "",
           "⚠️ 存在变化，本次保留上次发布版本。" if problems else "已通过构建检查。规则匹配不代表手机实际拦截成功。",
           "", *["- " + clean(x) for x in problems], "",
           "## 来源", "", *[f"- [{k if k != '黑白' else 'blackmatrix7'}]({url})" for k, url in SOURCES.items()],
           "", "## 范围", "",
           f"本次检查 {len(groups)} 个分组，含 {sum(len(g['rules']) for g in groups.values())} 条去重前规则。"
           + (f"合并后共 {len(hostnames(candidate))} 个解密主机名条目。" if candidate else ""),
           "保留原个人去广告模块。跳过墨鱼虎扑 goblin 拦截，京东 CDN 继续直连。"
           "不引入手机银行、TestFlight 改区和未选 App 的开屏规则。四个专项按原模块保留共享域名。",
           "", "## 主配置域名冲突检查", ""]
    if changes:
        out[-2:-2] = ["### 本次自动纳入", "", *changes, ""]
    for h in dict.fromkeys(hostnames(base) + [h for v in groups.values() for h in v["hosts"]] + ["dgstatic.jd.com"]):
        matches = domains.intersection(".".join(h.split(".")[i:]) for i in range(h.count("."))) if "*" not in h else set()
        if matches:
            out.append(f"- {h} 命中 AdRules 后缀 {', '.join(sorted(matches))}，请检查放行顺序。")
    if out[-1] == "":
        out.append("未发现精确主机命中 AdRules 后缀。")
    out.extend(["", "## 接口比对", "",
                "仅归一化协议、点和斜杠转义。按相同 URL 表达式列出动作，不把同路径当作脚本等价。"
                "聚合库可能复用奶思等来源，不重复计票。空白表示没有同表达式记录。",
                "", "| 分组 | 规则数 | 奶思 | sr-adblock | blackmatrix7 |",
                "|---|---:|---:|---:|---:|"])
    details = []
    active = set()
    for name, group in groups.items():
        keys = {norm(l.split(" url ")[0]): l.split(" url ")[1].split()[0]
                for l in group["rules"] if " url " in l}
        active.update(keys)
        counts = [str(len(keys.keys() & r.keys())) for r in refs.values()]
        out.append(f"| {name} | {len(group['rules'])} | " + " | ".join(counts) + " |")
        for key, action in keys.items():
            if any(key in ref for ref in refs.values()):
                details.append("| " + " | ".join([name, clean(key), action] +
                    [", ".join(sorted(r.get(key, []))) for r in refs.values()]) + " |")
    out.extend(["", "### 同接口的动作对照", "", "| 分组 | 地址 | 墨鱼 | 奶思 | 聚合 | blackmatrix7 |",
                "|---|---|---|---|---|---|", *details, "", "## 其他来源的候选接口", "",
                "仅列已选具体主机上的疑似广告地址，可能与正则规则重叠，不自动启用。", ""])
    hosts = {h for g in groups.values() for h in g["hosts"] if "*" not in h}
    for key in sorted(set().union(*refs.values()) - active):
        if key.split("/")[0] in hosts and re.search(r"splash|advert|/ads?\b|startup", key, re.I):
            sources = "、".join(k for k, r in refs.items() if key in r)
            out.append(f"- {sources}  {clean(key[:180])}")
    return "\n".join(out).strip() + "\n"


def write(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(text.encode())
    tmp.replace(path)


def build(offline=False, approve=False):
    data = download(ROOT / ".private", offline)
    refs, domains = check_sources(data)
    apps = json.loads(CONFIG.read_text(encoding="utf8"))
    groups = select(data, apps)
    base = BASE.read_text(encoding="utf8")
    lock = {} if approve else json.loads(LOCK.read_text(encoding="utf8"))
    issues = [] if approve else review(groups, lock, refs)
    candidate = None if issues else render(base, groups)
    changes = [] if approve or issues else [
        f"- {tag} {clean(line)}" for tag, g in groups.items()
        for line in g["rules"] if digest(line) not in lock[tag]["rules"]]
    result = report(groups, base, refs, domains, issues, candidate, changes)
    if candidate:
        urls = set(re.findall(r"script-path=([^,\s]+)", candidate))
        def validate_js(url):
            if not url.startswith(RAW):
                raise ValueError("脚本地址异常")
            js = fetch(url, ROOT / ".private", offline)
            if "$done" not in js and "function" not in js:
                raise ValueError(f"脚本内容异常 {url}")
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(validate_js, sorted(urls)))
        if not all(x in candidate for x in split_base(base)["Script"]):
            raise ValueError("自定义脚本丢失")
        write(TARGET, candidate)
        write(LOCK, json.dumps(manifest(groups), ensure_ascii=False, indent=2) + "\n")
    write(REPORT, result)
    print(result.splitlines()[2])
    return not issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="复用上次下载")
    parser.add_argument("--approve", action="store_true", help="人工核对上游差异后重设基线")
    args = parser.parse_args()
    raise SystemExit(0 if build(args.offline, args.approve) else 2)
