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
    if invalid(name) or name in SPECIAL or not line.endswith(" url reject-200"):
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


def invalid(name):
    return bool(re.search(r"\[(?:invalid|deprecated|disabled|失效|已失效)\]", name, re.I))


def module_patterns(text):
    """Index only the module that is published or has passed approval."""
    for section, lines in split_base(text).items():
        for line in lines:
            if line.startswith("URL-REGEX,"):
                _, pattern, action = line.split(",", 2)
            elif section == "Script":
                pattern = line.split("pattern=", 1)[1].split(", script-path=", 1)[0]
                action = "脚本"
            elif section == "Body Rewrite":
                pattern, action = line.split()[1], "响应改写"
            elif section in ("URL Rewrite", "Map Local"):
                pattern, action = line.split()[0], "重写"
            else:
                continue
            yield re.compile(pattern), action


def domain_checks(module, domains):
    policies = []
    decrypted = set(hostnames(module))
    hosts = decrypted.copy()
    for line in split_base(module)["Rule"]:
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
            kind, host, policy = line.split(",")
            if policy == "DIRECT":
                hosts.add(host)
            policies.append((kind, host, policy))
    patterns = list(module_patterns(module))
    for h in sorted(hosts):
        if "*" in h:
            continue
        hit = next((d for d in (".".join(h.split(".")[i:]) for i in range(h.count(".")))
                    if d in domains), None)
        if not hit:
            continue
        matches = {p for kind, host, p in policies
                   if h == host or (kind == "DOMAIN-SUFFIX" and h.endswith("." + host))}
        actions = set()
        for regex, action in patterns if h in decrypted else ():
            prefix = regex.pattern.replace("\\/", "/").split("://", 1)
            if len(prefix) != 2:
                continue
            authority = prefix[1].split("/", 1)[0]
            # Ignore catch-all WordPress/AMDC handlers unrelated to the listed service.
            if authority.startswith(")?") or "amdc/mobileDispatch" in prefix[1]:
                continue
            try:
                matched = re.fullmatch(authority, h)
            except re.error:
                continue
            if matched:
                actions.add(action)
        if len(matches) > 1:
            status = "策略冲突，检查顺序"
        elif "DIRECT" in matches:
            status = "显式直连，保留例外"
        elif actions & {"脚本", "响应改写", "DIRECT"}:
            status = "需核查，域名拦截可能抢先"
        elif matches or actions:
            status = "拦截重叠，范围或响应可能不同"
        else:
            status = "需核查，未识别接口动作"
        yield h, hit, status, "、".join(sorted(matches | actions)) or "—"


def candidates(refs, module):
    hosts = set(hostnames(module))
    patterns = list(module_patterns(module))
    existing = {norm(p.pattern) for p, _ in patterns}
    for key in sorted(set().union(*refs.values()) - existing):
        if key.split("/")[0] not in hosts or not re.search(r"splash|advert|/ads?\b|startup", key, re.I):
            continue
        # Only try a literal sample. A match cannot establish regex containment.
        literal = key.removesuffix("$").replace(r"\?", "?")
        actions = set()
        if len(literal) <= 250 and re.fullmatch(r"[\w./?=&%-]+", literal):
            actions = {action for p, action in patterns if p.search("https://" + literal)}
        sources = "、".join(label(k) for k, r in refs.items() if key in r)
        yield key, sources, sorted(actions)


def label(key):
    return {"黑白": "blackmatrix7", "聚合": "sr-adblock", "奶思": "fmz200",
            "jingdong[invalid]": "京东（上游标记失效）"}.get(key, key)


def source_date(text):
    match = re.search(r"(?im)^.*?(?:@UpdateTime|#!date|#!update|# Update)[=:\s]+"
                      r"(\d{4}-\d\d-\d\d(?: \d\d:\d\d:\d\d)?)", text[:2000])
    return match[1] if match else "未声明"


def diff_lines(groups, lock):
    for name in sorted(groups.keys() | lock.keys()):
        group = groups.get(name, {"rules": [], "hosts": []})
        prev = lock.get(name, {"rules": [], "hosts": []})
        old = prev["rules"]
        new = [digest(line) for line in group["rules"]]
        for h in sorted(set(prev["hosts"]) ^ set(group["hosts"])):
            yield f"{name} {'新增' if h in group['hosts'] else '移除'}主机 {h}"
        for line in group["rules"]:
            if digest(line) not in old:
                yield f"{name} 新增或修改 {line[:180]}"
        for sha in old:
            if sha not in new:
                yield f"{name} 移除或替换旧规则 {sha[:12]}"
        if [v for v in new if v in old] != [v for v in old if v in new]:
            yield f"{name} 原规则顺序或数量变化"


def report(groups, lock, data, refs, domains, problems, candidate, published, scripts, offline):
    module = candidate or published
    flags = [n for n in groups if invalid(n)]
    baseline = json.loads((ROOT / "config/script-sha256.json").read_text(encoding="utf8"))
    changed = sorted(u for u in scripts.keys() | baseline.keys() if scripts.get(u) != baseline.get(u))
    checks = list(domain_checks(module, domains))
    risks = sum(status.startswith(("需核查", "策略冲突")) for _, _, status, _ in checks)
    overlaps, pending = [], []
    for key, sources, actions in candidates(refs, module):
        note = "、".join(actions) if actions else "待核对"
        (overlaps if actions else pending).append(f"| {clean(key)} | {sources} | {note} |")
    state = "审核未通过，保留上次发布版" if problems else (
        "构建通过，模块内容未变化" if module == published else "构建通过，模块有更新")
    out = ["# Walter 去广告检查报告", "", f"**{state}**", "",
           f"上游标记失效 {len(flags)} 组 · 需核查域名 {risks} 个 · 脚本基线差异 {len(changed)} 项 · 候选接口 {len(pending)} 条",
           "", f"本次输入 {len(groups)} 组，共 {sum(len(g['rules']) for g in groups.values())} 条去重前规则。"
           f"模块含 {len(hostnames(module))} 个 MITM 条目，其中 {sum('*' in h for h in hostnames(module))} 个含通配符。",
           "", "[最近执行记录及时间](https://github.com/lh0410/shadowrocket-config/actions/workflows/adblock.yml) · "
           "静态检查不代表手机实际命中。", "", "## 需要留意", ""]
    for p in problems:
        out.append("- " + clean(p))
    for name in flags:
        out.append(f"- **{label(name)}** {clean(name)} 由上游标记，涉及 {len(groups[name]['rules'])} 条输入。"
                   "已有规则保留，新增不自动纳入。")
        for line in groups[name]["rules"]:
            out.append("  - " + chr(96) + line.split(" url ")[0].replace(chr(96), "") + chr(96))
    for u in changed:
        out.append(f"- 脚本 {clean(u.split('/')[-1])} 指纹 {baseline.get(u, '无')[:12]} → {scripts.get(u, '无')[:12]}，请核对源码。")
    if not (flags or problems or changed):
        out.append("没有分组、审核或脚本告警。")
    out.extend(["", "## 与已批准规则相比", ""])
    out.extend(["- " + clean(l) for l in diff_lines(groups, lock)] or ["规则指纹、顺序及各组主机列表未变化。"])
    out.extend(["", "## AdRules 域名重叠", "",
                "检查具体主机与 DOMAIN-SUFFIX 的交集。通配符未展开。直连例外和重复拦截无需一律放行。",
                "", "| 主机 | 命中后缀 | 模块动作 | 判断 |", "|---|---|---|---|"])
    out.extend(f"| {h} | {hit} | {actions} | {status} |" for h, hit, status, actions in checks)
    for title, rows in [("候选接口，未自动启用", pending), ("已有规则命中 HTTPS 样例", overlaps)]:
        out.extend(["", "## " + title, "", "| 地址或表达式 | 来源 | 本地动作 |", "|---|---|---|",
                    *(rows or ["| 无 | — | — |"])])
    out.extend(["", "仅用具体地址测试，复杂正则留待人工核对。样例命中无法证明所有路径或响应等价。", ""])
    counts, details = [], []
    for name, group in groups.items():
        keys = {norm(l.split(" url ")[0]): l.split(" url ")[1].split()[0]
                for l in group["rules"] if " url " in l}
        hits = [len(keys.keys() & ref.keys()) for ref in refs.values()]
        kept = sum(line == f"# {name}" for line in module.splitlines())
        counts.append(f"| {label(name)} | {len(group['rules'])} | {kept} | {len(keys)} | " +
                      " | ".join(map(str, hits)) + " |")
        for key, action in keys.items():
            if any(key in ref for ref in refs.values()):
                details.append("| " + " | ".join([label(name), clean(key), action] +
                    [", ".join(sorted(r.get(key, []))) or "—" for r in refs.values()]) + " |")
    out.extend(["## 分组与来源对照", "",
                "输入按墨鱼分组计算，模块列按去重后归属统计，不含个人基线。审核未通过时模块列取旧版。"
                "后三列按归一化接口表达式统计，0 仅表示未找到相同写法。sr-adblock 可能转载其他来源，不计独立票。",
                "", "| 分组 | 输入 | 模块 | 接口 | fmz200 | sr-adblock | blackmatrix7 |",
                "|---|---:|---:|---:|---:|---:|---:|", *counts,
                "", "<details><summary>同接口动作明细</summary>", "",
                "| 分组 | 地址 | 墨鱼 | fmz200 | sr-adblock | blackmatrix7 |",
                "|---|---|---|---|---|---|", *details, "", "</details>", "",
                "## 来源与脚本", "",
                "| 来源 | 文件标注时间 | 读取状态 |", "|---|---|---|"])
    for name, url in SOURCES.items():
        out.append(f"| [{label(name)}]({url}) | {source_date(data[name])} | {'缓存' if offline else '下载成功'} |")
    out.extend(["", f"检查 {len(scripts)} 个脚本。指纹基于换行标准化后的文本，基线只用于告警，未锁定手机端下载内容。",
                "", "<details><summary>脚本 SHA-256 前 12 位</summary>", "",
                *[f"- [{url.rsplit('/', 1)[1]}]({url}) {sha[:12]}" for url, sha in sorted(scripts.items())],
                "", "</details>"])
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
    lock = {} if not LOCK.exists() and approve else json.loads(LOCK.read_text(encoding="utf8"))
    issues = [] if approve else review(groups, lock, refs)
    candidate = None if issues else render(base, groups)
    published = TARGET.read_text(encoding="utf8") if TARGET.exists() else ""
    urls = sorted(set(re.findall(r"script-path=([^,\s]+)", candidate or published)))

    def validate_js(url):
        if not url.startswith(RAW):
            raise ValueError("脚本地址异常")
        js = fetch(url, ROOT / ".private", offline)
        if "$done" not in js and "function" not in js:
            raise ValueError(f"脚本内容异常 {url}")
        return digest(js)

    with ThreadPoolExecutor(4) as pool:
        scripts = dict(zip(urls, pool.map(validate_js, urls)))
    result = report(groups, lock, data, refs, domains, issues, candidate, published, scripts, offline)
    if candidate:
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
