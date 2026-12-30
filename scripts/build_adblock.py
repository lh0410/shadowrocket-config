"""从原生 Shadowrocket 上游模块按高频应用精选合并，并执行规则与脚本指纹审核。绝不执行上游 JS。"""
import argparse
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/apps.json"
BASE = ROOT / "modules/adblock.sgmodule"
TARGET = ROOT / "modules/walter-merged.sgmodule"
REPORT = ROOT / "adblock-report.md"
LOCK = ROOT / "config/approved.json"
SCRIPT_LOCK = ROOT / "config/script-sha256.json"
RAW = "https://raw.githubusercontent.com/"

UKIX_JD = RAW + "Reukix/ukix/refs/heads/main/js/adblock/jd.js"
SOURCES = {
    "ukix 京东": RAW + "Reukix/ukix/main/Script/JD.sgmodule",
    "奶思": RAW + "fmz200/wool_scripts/main/Shadowrocket/module/blockAds.srmodule",
    "AdRules": RAW + "Cats-Team/AdRules/main/adrules_domainset.txt",
}

SECTIONS = ("Rule", "Header Rewrite", "URL Rewrite", "Map Local", "Body Rewrite", "Script")
DOMAIN_RULE_PREFIXES = ("DOMAIN,", "DOMAIN-SUFFIX,", "DOMAIN-KEYWORD,", "IP-CIDR,", "IP-CIDR6,")

# 个人基线保护域：严禁上游引入对这些主机的拦截或重写，保障虎扑不白屏、值得买跳转京东、12306 脚本直连
PROTECTED_HOSTS = ("dgstatic.jd.com", "goblin.hupu.com")

# 剔除上游分组中混入的无关域、已整域拦截的冗余重写或已知错误正则
SKIP = {
    "高德地图": (
        "shouji.sougou.com",
        "u51.me",
        "optimus-ads\\.amap\\.com\\/uploadimg",
        "optimus-ads.amap.com/uploadimg",
    ),
    "中国联通": (
        "[^(apple|10010)]",
        "m1\\.ad\\.10010\\.com\\/noticeMag",
        "m1.ad.10010.com/noticeMag",
    ),
}

# 允许引用的上游脚本仓库白名单前缀
ALLOWED_SCRIPT_PREFIXES = (
    UKIX_JD + "?v=",
    RAW + "lh0410/shadowrocket-config/",
    RAW + "fmz200/wool_scripts/",
    RAW + "ishowshu/qx/",
    RAW + "zirawell/R-Store/",
    RAW + "kokoryh/Script/",
)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(text.encode())
    tmp.replace(path)


def fetch_raw(url):
    """仅从网络下载并做基本安全校验，不直接写缓存，确保整批成功后再原子落盘。"""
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
            return text
        except (OSError, ValueError) as exc:
            if attempt == 2:
                raise ValueError(f"{url} 下载失败 {exc}") from exc
            time.sleep(2 ** attempt)


def fetch(url, cache=None, offline=False):
    path = cache / digest(url) if cache else None
    if offline:
        return path.read_text(encoding="utf8")
    text = fetch_raw(url)
    if path:
        write(path, text)
    return text


def download(cache, offline):
    """整批下载全部源并校验通过后再统一写缓存，避免中途失败导致新旧缓存混杂。"""
    if offline:
        return {key: fetch(url, cache, offline=True) for key, url in SOURCES.items()}
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(SOURCES, pool.map(fetch_raw, SOURCES.values())))
    if cache:
        for url, text in zip(SOURCES.values(), results.values()):
            write(cache / digest(url), text)
    return results


def hostnames(text):
    return list(dict.fromkeys(
        h.strip()
        for line in text.splitlines()
        if line.startswith("hostname = ")
        for h in line.split("=", 1)[1].replace("%APPEND%", "").split(",")
        if h.strip()
    ))


def split_sections(text):
    sections = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections.setdefault(current, [])
        elif current and line and not line.startswith(("#", ";", "hostname =")):
            sections[current].append(line)
    return sections


def parse_adrules(text):
    """兼容 AdRules 的 DOMAIN-SET（+.domain）与 RULE-SET（DOMAIN-SUFFIX,domain）两种格式。"""
    domains = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("+."):
            domains.add(line[2:].lower())
        elif line.startswith("DOMAIN-SUFFIX,"):
            domains.add(line.split(",", 2)[1].strip().lower())
    return domains


def check_sources(data):
    ns_text = data["奶思"]
    if ns_text.count("# > ") < 100 or "[Map Local]" not in ns_text or "[Script]" not in ns_text:
        raise ValueError("奶思上游模块格式异常")
    domains = parse_adrules(data["AdRules"])
    if len(domains) < 10000:
        raise ValueError("AdRules 域名列表异常")
    return domains


def parse_naisi_groups(text):
    """按 [Section] 与 `# > 应用名` 解析奶思原生 Shadowrocket 模块。"""
    parsed = {}
    section = None
    group = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            group = None
            continue
        if line.startswith("# > "):
            group = line[4:].strip()
            continue
        if not section or not group or section not in SECTIONS:
            continue
        if not line or line.startswith(("#", ";", "//", "hostname =")):
            continue
        parsed.setdefault(group, []).append((section, line))
    return parsed


def validate_rule(section, line):
    """验证单条原生规则的语法、保护域名约束与脚本地址白名单。"""
    normalized = line.lower().replace("\\.", ".")
    for protected in PROTECTED_HOSTS:
        if protected in normalized:
            raise ValueError(f"上游规则触碰个人保护域名 {protected}: {line[:120]}")
    if "{{{" in line or "}}}" in line:
        raise ValueError(f"上游规则包含未展开模板参数: {line[:120]}")

    if section == "Rule":
        if line.startswith("URL-REGEX,"):
            parts = line.split(",", 2)
            if len(parts) != 3:
                raise ValueError(f"URL-REGEX 格式错误: {line}")
            re.compile(parts[1].strip('"'))
        return
    if section == "Script":
        if " = " not in line or "pattern=" not in line or "script-path=" not in line:
            raise ValueError(f"Script 格式错误: {line[:120]}")
        pat = line.split("pattern=", 1)[1].split(", script-path=", 1)[0]
        if "," in pat:
            raise ValueError(f"Script pattern 含未转义逗号: {pat}")
        re.compile(pat)
        url = re.search(r"script-path=([^,\s]+)", line)
        if not url or not url[1].startswith(ALLOWED_SCRIPT_PREFIXES):
            raise ValueError(f"非白名单脚本地址: {url[1] if url else line}")
        return
    if section == "Body Rewrite":
        parts = line.split()
        if len(parts) < 3 or parts[0] not in ("http-response", "http-response-jq"):
            raise ValueError(f"Body Rewrite 格式错误: {line[:120]}")
        re.compile(parts[1])
        return
    if section in ("URL Rewrite", "Map Local", "Header Rewrite"):
        re.compile(line.split()[0])


# 仅替换已核对的闲鱼首页脚本。上游变更仍须触发规则审核。
GOOFISH_HOME = r"^https:\/\/(g-)?acs\.m\.goofish\.com\/gw\/mtop\.taobao\.idlehome\.home\.nextfresh\/"
GOOFISH_HOME_SCRIPT = (
    f"商品信息流广告 = type=http-response, pattern={GOOFISH_HOME}, "
    "script-path=https://raw.githubusercontent.com/ishowshu/qx/refs/heads/main/script/goofish.js, requires-body=true"
)
GOOFISH_SEARCH = r"^https:\/\/g-acs\.m\.goofish\.com\/gw\/mtop\.taobao\.idlemtopsearch\.search\/"
GOOFISH_SEARCH_SCRIPT = (
    f"搜索结果信息流广告 = type=http-response, pattern={GOOFISH_SEARCH}, "
    "script-path=https://raw.githubusercontent.com/ishowshu/qx/refs/heads/main/script/goofish.js, requires-body=true"
)
GOOFISH_HOME_JQ = (
    'if (.data | type) == "object" then '
    'del(.data.widgetReturnDO, .data.bannerReturnDO) | .data.homeTopList = [] | '
    'if (.data.sections | type) == "array" then .data.sections |= map(select('
    '.data.cardTypeValue == "Item" and .data.bizType != "AD" and .data.bizType != "homepage" and '
    '.template.name != "fish_home_yunying_card_d3" and .template.name != "idlefish_seafood_market" and '
    '.template.name != "fish_home_chat_room")) else . end else . end'
)


def jd_rules(naisi, ukix, hosts):
    """奶思提供域名、HTTPDNS 和组件规则，client.action 只使用 ukix 的响应脚本。"""
    sections = split_sections(ukix)
    scripts = sections.get("Script", [])
    maps = sections.get("Map Local", [])
    if hosts != ["api.m.jd.com"] or hostnames(ukix) != hosts or len(scripts) != 1 or not maps:
        raise ValueError("ukix 京东主机或规则结构变化，请审核")
    if not any(line.startswith("DOMAIN-SUFFIX,jddebug.com,REJECT") for sec, line in naisi if sec == "Rule"):
        raise ValueError("奶思京东分组缺少 jddebug.com 拦截，请重新核对 ukix 诊断规则")
    # jddebug.com 已由奶思整域拦截，无须重复引入诊断 URL 规则。
    selected = [(sec, line) for sec, line in naisi if sec != "Script"]
    return selected + [("Map Local", line) for line in maps] + [("Script", scripts[0])]


def select(data, apps):
    """按 apps.json 精选高频 MITM 分组与零 MITM 纯域名分组。"""
    upstream = parse_naisi_groups(data["奶思"])
    mitm_cfg = apps.get("mitm", {})
    domain_only_cfg = apps.get("domain_only", [])
    overlap = set(mitm_cfg) & set(domain_only_cfg)
    if overlap:
        raise ValueError(f"分组同时出现在 mitm 与 domain_only: {sorted(overlap)}")

    groups = {}
    for name, raw_hosts in mitm_cfg.items():
        hosts = raw_hosts.split() if isinstance(raw_hosts, str) else list(raw_hosts)
        if not hosts or not all(re.fullmatch(r"[\w*-]+(?:\.[\w-]+)+", h) for h in hosts):
            raise ValueError(f"{name} 存在非法或空 MITM 域名")
        if any("*" in h for h in hosts):
            raise ValueError(f"{name} 禁止配置通配符 MITM 域名: {hosts}")
        raw_rules = upstream.get(name, [])
        if name == "京东":
            raw_rules = jd_rules(raw_rules, data["ukix 京东"], hosts)
        rules = []
        for sec, line in raw_rules:
            if any(word in line for word in SKIP.get(name, ())):
                continue
            if name == "闲鱼" and sec == "Script" and line == GOOFISH_HOME_SCRIPT:
                sec, line = "Body Rewrite", f"http-response-jq {GOOFISH_HOME} '{GOOFISH_HOME_JQ}'"
            validate_rule(sec, line)
            rules.append(f"[{sec}] {line}")
        if not rules:
            raise ValueError(f"{name} 未匹配到任何有效规则")
        groups[name] = {"mode": "mitm", "hosts": hosts, "rules": rules}

    for name in domain_only_cfg:
        raw_rules = upstream.get(name, [])
        rules = []
        for sec, line in raw_rules:
            if sec != "Rule" or not line.startswith(DOMAIN_RULE_PREFIXES):
                continue
            if any(word in line for word in SKIP.get(name, ())):
                continue
            validate_rule(sec, line)
            rules.append(f"[{sec}] {line}")
        if not rules:
            raise ValueError(f"{name} 未匹配到任何纯域名拦截规则")
        groups[name] = {"mode": "domain_only", "hosts": [], "rules": rules}

    return groups


def norm_pattern(pattern):
    return re.sub(
        r"^\^?https?\??://",
        "",
        pattern.replace("(http|https)", "https?").replace("\\/", "/").replace("\\.", "."),
    )


def rule_key(section, line):
    """生成跨个人基线与上游分组的规范化去重键和动作标识。"""
    if section == "Rule":
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "DOMAIN-KEYWORD,")):
            kind, target, policy = (p.strip() for p in line.split(",", 2))
            # 同一域名同时出现 DOMAIN 与 DOMAIN-SUFFIX 时按目标主机归一化，避免重复
            norm_kind = "HOST" if kind in ("DOMAIN", "DOMAIN-SUFFIX") else kind
            return f"Rule:{norm_kind}:{target.lower()}", policy.upper()
        if line.startswith(("IP-CIDR,", "IP-CIDR6,")):
            parts = [p.strip() for p in line.split(",")]
            return f"Rule:{parts[0]}:{parts[1]}", parts[2].upper()
        if line.startswith("URL-REGEX,"):
            _, pat, policy = line.split(",", 2)
            return f"URL:{norm_pattern(pat.strip('\"'))}", policy.upper()
        return f"Rule:{line}", line
    if section == "Script":
        body = line.split(" = ", 1)[1].strip()
        pat = body.split("pattern=", 1)[1].split(", script-path=", 1)[0]
        return f"Script:{norm_pattern(pat)}", body
    if section == "Body Rewrite":
        parts = line.split(None, 2)
        return f"Body:{norm_pattern(parts[1])}", f"{parts[0]} {parts[2]}"
    if section in ("URL Rewrite", "Map Local", "Header Rewrite"):
        parts = line.split(None, 1)
        return f"{section}:{norm_pattern(parts[0])}", parts[1]
    return f"{section}:{line}", line


def beijing_now():
    """返回北京时间 YYYY-MM-DD HH:MM 格式的时间戳。"""
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def extract_date(text):
    match = re.search(r"^#!date=(\d{4}-\d{2}-\d{2} \d{2}:\d{2})$", text, re.M)
    return match[1] if match else None


def strip_date(text):
    """剥离顶部更新时间字段，用于判断模块实际规则内容是否变化。"""
    cleaned = re.sub(r"（更新：\d{4}-\d{2}-\d{2} \d{2}:\d{2}）", "", text)
    return re.sub(r"^#!date=\d{4}-\d{2}-\d{2} \d{2}:\d{2}\n", "", cleaned, flags=re.M)


def render_personal(names, stamp):
    """合并本地片段，保留个人规则顺序和注释。"""
    root = ROOT / "rules"
    sections = {key: [] for key in SECTIONS}
    hosts = {}
    seen = set()
    scripts = set()
    if not names:
        raise ValueError("个人规则清单不能为空")
    for name in names:
        if not re.fullmatch(r"[a-z0-9_-]+", name):
            raise ValueError(f"无效个人分组: {name}")
        source = (root / f"{name}.sgmodule").read_text(encoding="utf8")
        hosts.update(dict.fromkeys(hostnames(source)))
        parts = re.split(r"^\[([^\]]+)\]\s*$", source, flags=re.M)
        if parts[0].strip() or len(parts) == 1:
            raise ValueError(f"个人分组缺少分区: {name}")
        for sec, body in zip(parts[1::2], parts[2::2]):
            if sec == "MITM":
                if not re.fullmatch(r"hostname = %APPEND% [a-z0-9., -]+", body.strip()):
                    raise ValueError(f"无效解密配置: {name}")
                continue
            if sec not in sections:
                raise ValueError(f"未知分区: {name} [{sec}]")
            sections[sec].append(body.strip())
        for sec, lines in split_sections(source).items():
            for line in lines:
                key, _ = rule_key(sec, line)
                if key in seen:
                    raise ValueError(f"个人规则重复或冲突: {name} {key}")
                seen.add(key)
                if sec == "Script":
                    label = line.split(" = ", 1)[0]
                    if label in scripts:
                        raise ValueError(f"个人脚本重名: {label}")
                    scripts.add(label)

    header = (root / "header.txt").read_text(encoding="utf8").replace("{stamp}", stamp)
    out = [header.rstrip()]
    for sec, blocks in sections.items():
        if blocks:
            out.append(f"[{sec}]\n" + ("\n" if sec == "Script" else "\n\n").join(blocks))
    if hosts:
        out.append("[MITM]\nhostname = %APPEND% " + ", ".join(hosts))
    return "\n\n".join(out) + "\n"


def render(base, groups, updated_at=None):
    """以个人基线 adblock.sgmodule 为首，按原生分区合并精选规则并防重名/冲突。"""
    sections = split_sections(base)
    hosts = dict.fromkeys(hostnames(base))
    seen = {}
    base_keys = set()

    # 先将个人基线录入去重表，确保个人基线绝对优先且不被上游覆盖或冲突
    for sec, lines in sections.items():
        for line in lines:
            k, action = rule_key(sec, line)
            seen[k] = (action, "个人基线")
            base_keys.add(k)

    for name, group in groups.items():
        hosts.update(dict.fromkeys(group["hosts"]))
        for entry in group["rules"]:
            sec, line = entry[1:].split("] ", 1)
            k, action = rule_key(sec, line)
            # 原始搜索脚本仍参与上游指纹审核，仅在本地同路径 JQ 存在时跳过重复执行。
            if (name == "闲鱼" and sec == "Script" and line == GOOFISH_SEARCH_SCRIPT
                    and f"Body:{norm_pattern(GOOFISH_SEARCH)}" in base_keys):
                continue
            if k in seen:
                prev_action, prev_owner = seen[k]
                if prev_owner == "个人基线":
                    if prev_action != action:
                        raise ValueError(f"上游规则与个人基线冲突 {name}: {line[:120]}")
                    continue
                if prev_action != action:
                    raise ValueError(f"上游同接口响应冲突 {name} vs {prev_owner}: {k}")
                continue
            seen[k] = (action, name)
            out_line = line
            if sec == "Script":
                # 统一用分组名 + 规则哈希命名，防止上游同名脚本（如滴滴多条均叫“滴滴出行”）互相覆盖
                body = line.split(" = ", 1)[1].strip()
                out_line = f"{name}_{digest(body)[:10]} = {body}"
            sections.setdefault(sec, []).extend([f"# {name}", out_line])

    stamp = updated_at or beijing_now()
    out = [
        "#!name=walter去广告（精选合并）",
        f"#!desc=个人规则优先，精选奶思与 ukix 京东规则。启用前停用旧版及其他去广告模块。（更新：{stamp}）",
        f"#!date={stamp}",
        "# 自动生成，来源及署名见 adblock-report.md。奶思 fmz200、Reukix、怎么肥事、zirawell、ishowshu、kokoryh、lh0410。",
        "# 奶思规则与什么值得买规则沿用 GPL-3.0，见 licenses/fmz200-wool_scripts-GPL-3.0.txt。",
    ]
    for sec in SECTIONS:
        if sections.get(sec):
            out.extend(["", f"[{sec}]", *sections[sec]])
    out.extend(["", "[MITM]", "hostname = %APPEND% " + ", ".join(hosts)])
    return "\n".join(out) + "\n"


def manifest(groups):
    return {
        k: {
            "mode": v["mode"],
            "hosts": v["hosts"].copy(),
            "rules": [digest(r) for r in v["rules"]],
        }
        for k, v in groups.items()
    }


def review(groups, old_rules, scripts, old_scripts):
    """严格审核门禁：任何分组、域名、规则变化，或远程脚本 SHA-256 变化均阻断自动发布。"""
    problems = []
    for name in sorted(set(groups) ^ set(old_rules)):
        problems.append(f"{name} 分组变化")
    for name, group in groups.items():
        if name not in old_rules:
            continue
        prev = old_rules[name]
        if group["mode"] != prev.get("mode"):
            problems.append(f"{name} 模式变化 ({prev.get('mode')} → {group['mode']})")
        if group["hosts"] != prev.get("hosts", []):
            problems.append(f"{name} MITM 域名变化")
        accepted = prev.get("rules", [])
        current = [digest(r) for r in group["rules"]]
        if current != accepted:
            added = [r for r in group["rules"] if digest(r) not in accepted]
            removed = [h for h in accepted if h not in current]
            if removed or [h for h in current if h in accepted] != [h for h in accepted if h in current]:
                problems.append(f"{name} 已批准规则被移除、替换或重排（移除 {len(removed)} 条）")
            for item in added:
                problems.append(f"{name} 新规则待审核 {digest(item)[:12]} {item[:160]}")
    for url in sorted(scripts.keys() | old_scripts.keys()):
        old_sha = old_scripts.get(url)
        new_sha = scripts.get(url)
        if old_sha != new_sha:
            fname = url.rsplit("/", 1)[-1]
            problems.append(
                f"脚本指纹变化 {fname}: {(old_sha or '无')[:12]} → {(new_sha or '无')[:12]}，请核对源码"
            )
    return problems


def clean(s):
    return s.replace("|", "｜").replace("<", "＜").replace(">", "＞").replace("`", "'").replace("@", "＠")


def module_patterns(text):
    for section, lines in split_sections(text).items():
        for line in lines:
            if line.startswith("URL-REGEX,"):
                _, pattern, action = line.split(",", 2)
                pattern = pattern.strip('"')
            elif section == "Script":
                pattern = line.split("pattern=", 1)[1].split(", script-path=", 1)[0]
                action = "脚本"
            elif section == "Body Rewrite":
                pattern, action = line.split()[1], "响应改写"
            elif section in ("URL Rewrite", "Map Local", "Header Rewrite"):
                pattern, action = line.split()[0], "重写"
            else:
                continue
            yield re.compile(pattern), action


def domain_checks(module, domains):
    policies = []
    decrypted = set(hostnames(module))
    hosts = decrypted.copy()
    for line in split_sections(module).get("Rule", []):
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
            kind, host, policy = (p.strip() for p in line.split(",", 2))
            if policy.upper() == "DIRECT":
                hosts.add(host)
            policies.append((kind, host, policy.upper()))
    patterns = list(module_patterns(module))
    for h in sorted(hosts):
        if "*" in h:
            continue
        hit = next(
            (d for d in (".".join(h.split(".")[i:]) for i in range(h.count("."))) if d in domains),
            None,
        )
        if not hit:
            continue
        matches = {
            p for kind, host, p in policies
            if h == host or (kind == "DOMAIN-SUFFIX" and h.endswith("." + host))
        }
        actions = set()
        for regex, action in patterns if h in decrypted else ():
            prefix = regex.pattern.replace("\\/", "/").split("://", 1)
            if len(prefix) != 2:
                continue
            authority = prefix[1].split("/", 1)[0]
            try:
                if re.fullmatch(authority, h):
                    actions.add(action)
            except re.error:
                continue
        if len(matches) > 1:
            status = "策略冲突，检查顺序"
        elif "DIRECT" in matches:
            status = "显式直连，保留例外"
        elif actions & {"脚本", "响应改写"}:
            status = "需核查，域名拦截可能抢先"
        elif matches or actions:
            status = "拦截重叠，范围或响应可能不同"
        else:
            status = "需核查，未识别接口动作"
        yield h, hit, status, "、".join(sorted(matches | actions)) or "—"


def source_date(text):
    match = re.search(
        r"(?im)^.*?(?:@UpdateTime|#!date|#!update|# Update)[=:\s]+"
        r"(\d{4}-\d\d-\d\d(?: \d\d:\d\d:\d\d)?)",
        text[:2000],
    )
    return match[1] if match else "未声明"


def diff_lines(groups, lock):
    for name in sorted(groups.keys() | lock.keys()):
        group = groups.get(name, {"rules": [], "hosts": []})
        prev = lock.get(name, {"rules": [], "hosts": []})
        old = prev.get("rules", [])
        new = [digest(r) for r in group["rules"]]
        for h in sorted(set(prev.get("hosts", [])) ^ set(group["hosts"])):
            yield f"{name} {'新增' if h in group['hosts'] else '移除'}主机 {h}"
        for item in group["rules"]:
            if digest(item) not in old:
                yield f"{name} 新增或修改 {item[:160]}"
        for sha in old:
            if sha not in new:
                yield f"{name} 移除或替换旧规则 {sha[:12]}"
        if [v for v in new if v in old] != [v for v in old if v in new]:
            yield f"{name} 原规则顺序或数量变化"


def report(groups, lock, data, domains, problems, candidate, published, scripts, old_scripts, offline):
    module = candidate or published
    changed_scripts = sorted(
        u for u in scripts.keys() | old_scripts.keys() if scripts.get(u) != old_scripts.get(u)
    )
    checks = list(domain_checks(module, domains))
    risks = sum(status.startswith(("需核查", "策略冲突")) for _, _, status, _ in checks)
    mitm_list = hostnames(module)
    mitm_groups = sum(1 for g in groups.values() if g["mode"] == "mitm")
    domain_groups = sum(1 for g in groups.values() if g["mode"] == "domain_only")
    state = (
        "审核未通过，保留上次发布版"
        if problems
        else ("构建通过，模块内容未变化" if module == published else "构建通过，模块有更新")
    )

    out = [
        "# Walter 去广告检查报告",
        "",
        f"**{state}**",
        "",
        f"待审核项 {len(problems)} 项 · 需核查域名 {risks} 个 · 脚本基线差异 {len(changed_scripts)} 项",
        "",
        f"本次上游精选 {mitm_groups} 个高频 MITM 分组 + {domain_groups} 个零 MITM 纯域名分组（另含个人规则），"
        f"共 {sum(len(g['rules']) for g in groups.values())} 条上游输入规则。"
        f"合并模块共含 {len(mitm_list)} 个 MITM 主机，其中 {sum('*' in h for h in mitm_list)} 个通配符。",
        "",
        "[最近执行记录及时间](https://github.com/lh0410/shadowrocket-config/actions/workflows/adblock.yml) · "
        "静态检查不代表手机实际命中。",
        "",
        "## 需要留意",
        "",
    ]
    if problems:
        out.extend("- " + clean(p) for p in problems)
    else:
        out.append("没有分组、规则或脚本指纹告警。")

    out.extend(["", "## 与已批准规则相比", ""])
    out.extend(["- " + clean(l) for l in diff_lines(groups, lock)] or ["规则指纹、顺序及各组主机列表未变化。"])

    out.extend([
        "",
        "## AdRules 域名重叠",
        "",
        "检查具体主机与 AdRules DOMAIN-SET 的交集。直连例外和纯拦截重叠无需一律放行。",
        "",
        "| 主机 | 命中后缀 | 模块动作 | 判断 |",
        "|---|---|---|---|",
    ])
    out.extend(
        f"| {h} | {hit} | {actions} | {status} |" for h, hit, status, actions in checks
    ) if checks else out.append("| 无 | — | — | — |")

    rows = []
    for name, group in groups.items():
        by_sec = {}
        for item in group["rules"]:
            sec = item[1:].split("] ", 1)[0]
            by_sec[sec] = by_sec.get(sec, 0) + 1
        kept = sum(line == f"# {name}" for line in module.splitlines())
        mode_label = "MITM" if group["mode"] == "mitm" else "纯域名"
        detail = " / ".join(f"{s}:{c}" for s, c in by_sec.items())
        rows.append(
            f"| {clean(name)} | {mode_label} | {len(group['hosts'])} | {len(group['rules'])} | {kept} | {detail} |"
        )
    out.extend([
        "",
        "## 精选分组明细",
        "",
        "仅统计上游精选输入；个人基线（按 config/apps.json 的 personal 顺序合并）始终位于模块顶部优先生效。",
        "",
        "| 分组 | 模式 | MITM 域名数 | 输入规则 | 模块保留 | 分区构成 |",
        "|---|---|---:|---:|---:|---|",
        *rows,
        "",
        "## 来源与脚本",
        "",
        "| 来源 | 文件标注时间 | 读取状态 |",
        "|---|---|---|",
    ])
    for name, url in SOURCES.items():
        out.append(f"| [{name}]({url}) | {source_date(data[name])} | {'缓存' if offline else '下载成功'} |")
    out.extend([
        "",
        f"共校验 {len(scripts)} 个远程脚本的 SHA-256 指纹（换行标准化后文本）。任意指纹变化都会阻断自动发布并报错提醒，需人工核对源码后更新基线。",
        "",
        "<details><summary>脚本 SHA-256 前 12 位</summary>",
        "",
        *[f"- [{url.rsplit('/', 1)[1]}]({url}) `{sha[:12]}`" for url, sha in sorted(scripts.items())],
        "",
        "</details>",
    ])
    return "\n".join(out).strip() + "\n"


def validate_scripts(module_text, offline):
    urls = sorted(set(re.findall(r"script-path=([^,\s]+)", module_text)))

    def check_one(url):
        if not url.startswith(ALLOWED_SCRIPT_PREFIXES):
            raise ValueError(f"非白名单脚本地址: {url}")
        # 发布前离线验证本仓库脚本，联网构建仍检查实际订阅地址。
        local = re.fullmatch(re.escape(RAW + "lh0410/shadowrocket-config/main/scripts/") +
                             r"([a-z0-9-]+-adblock\.js)(?:\?v=[\w-]+)?", url)
        if offline and local:
            js = (ROOT / "scripts" / local[1]).read_text(encoding="utf8")
        else:
            js = fetch(url, ROOT / ".private", offline)
        if "$done" not in js and "function" not in js:
            raise ValueError(f"脚本内容异常 {url}")
        return digest(js)

    with ThreadPoolExecutor(4) as pool:
        return dict(zip(urls, pool.map(check_one, urls)))


def build(offline=False, approve=False):
    data = download(ROOT / ".private", offline)
    domains = check_sources(data)
    apps = json.loads(CONFIG.read_text(encoding="utf8"))
    groups = select(data, apps)
    previous = BASE.read_text(encoding="utf8") if BASE.exists() else ""
    base = render_personal(apps["personal"], extract_date(previous) or beijing_now())
    if strip_date(base) != strip_date(previous):
        base = render_personal(apps["personal"], beijing_now())
    lock = {} if not LOCK.exists() and approve else json.loads(LOCK.read_text(encoding="utf8"))
    old_scripts = {} if not SCRIPT_LOCK.exists() and approve else json.loads(SCRIPT_LOCK.read_text(encoding="utf8"))

    # 先试渲染以收集本次将启用的全部脚本 URL（并验证所有语法与基线冲突）
    published = TARGET.read_text(encoding="utf8") if TARGET.exists() else ""
    prev_date = extract_date(published)
    rendered = render(base, groups, updated_at=prev_date or beijing_now())
    if prev_date and strip_date(rendered) != strip_date(published):
        rendered = render(base, groups, updated_at=beijing_now())
    scripts = validate_scripts(rendered, offline)

    issues = [] if approve else review(groups, lock, scripts, old_scripts)
    candidate = None if issues else rendered
    result = report(groups, lock, data, domains, issues, candidate, published, scripts, old_scripts, offline)

    if candidate:
        if not all(x in candidate for x in split_sections(base).get("Script", [])):
            raise ValueError("个人基线自定义脚本丢失")
        write(BASE, base)
        write(TARGET, candidate)
        write(LOCK, json.dumps(manifest(groups), ensure_ascii=False, indent=2) + "\n")
        if approve or not SCRIPT_LOCK.exists():
            write(SCRIPT_LOCK, json.dumps(scripts, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    write(REPORT, result)
    print(result.splitlines()[2])
    return not issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="复用上次下载缓存")
    parser.add_argument("--approve", action="store_true", help="人工核对上游规则与脚本差异后重设基线")
    args = parser.parse_args()
    raise SystemExit(0 if build(args.offline, args.approve) else 2)
