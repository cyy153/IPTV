#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并多个公开直播源，测活筛选、失效自动替换、高清优先，生成 aptv-merged.m3u

个人测试用途，仅收集公开可访问的流地址。
"""

import os
import re
import sys
import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SOURCES = [
    {
        "name": "Kimentanm/aptv",
        "urls": [
            "https://raw.githubusercontent.com/Kimentanm/aptv/master/m3u/iptv.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/Kimentanm/aptv/master/m3u/iptv.m3u",
        ],
    },
    {
        "name": "vbskycn/iptv",
        "urls": [
            "https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
        ],
    },
    {
        "name": "fanmingming/itv",
        "urls": ["https://m3u.ibert.me/fmml_itv.m3u"],
    },
    {
        "name": "fanmingming/index",
        "urls": [
            "https://m3u.ibert.me/fmml_index.m3u",
            "https://raw.githubusercontent.com/fanmingming/live/main/tv/m3u/index.m3u",
        ],
    },
    {
        "name": "fanmingming/ipv4",
        "urls": [
            "https://raw.githubusercontent.com/fanmingming/live/main/tv/m3u/ipv4.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/fanmingming/live/main/tv/m3u/ipv4.m3u",
        ],
    },
    {
        "name": "YanG-1989",
        "urls": [
            "https://raw.githubusercontent.com/YanG-1989/m3u/main/Gather.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/YanG-1989/m3u/main/Gather.m3u",
        ],
    },

    {
        "name": "zbefine/iptv",
        "urls": [
            "https://raw.githubusercontent.com/zbefine/iptv/main/iptv.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/zbefine/iptv/main/iptv.m3u",
        ],
        "skip": r"港澳|香港|澳门|台湾|海外|国际|成人|酒店|VIP|日本|韩国|美国|欧洲|新马|测试",
    },
    {
        "name": "iptv-org/cn",
        "urls": [
            "https://iptv-org.github.io/iptv/countries/cn.m3u",
            "https://gh-proxy.com/https://iptv-org.github.io/iptv/countries/cn.m3u",
        ],
        "skip": r"港澳|香港|澳门|台湾|海外|国际|成人|VIP|日本|韩国|美国|欧洲",
    },
    {
        "name": "best-fan/iptv-sources",
        "urls": [
            "https://raw.githubusercontent.com/best-fan/iptv-sources/main/cn_all.m3u8",
            "https://gh-proxy.com/https://raw.githubusercontent.com/best-fan/iptv-sources/main/cn_all.m3u8",
        ],
        "skip": r"港澳|香港|澳门|台湾|海外|国际|成人|VIP|日本|韩国|美国|欧洲",
    },
    {
        "name": "kimwang1978/collect-txt",
        "urls": [
            "https://raw.githubusercontent.com/kimwang1978/collect-txt/main/bbxx365_lite.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/kimwang1978/collect-txt/main/bbxx365_lite.m3u",
        ],
        "skip": r"港澳|香港|澳门|台湾|海外|国际|成人|VIP|日本|韩国|美国|欧洲|斗鱼|虎牙|B站",
    },
    {
        "name": "imDazui/广东本地",
        "urls": [
            "https://raw.githubusercontent.com/imDazui/Tvlist-awesome-m3u-m3u8/master/m3u/%E5%B9%BF%E4%B8%9Ciptv.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/imDazui/Tvlist-awesome-m3u-m3u8/master/m3u/%E5%B9%BF%E4%B8%9Ciptv.m3u",
        ],
        "force_group": "广东频道·电信",
        "skip": (
            r"^CCTV|课堂|卫视$|^东方|^上海|^天津|^北京|^湖南|^浙江|^江苏|^安徽|^山东|^江西|^湖北|^辽宁|"
            r"^黑龙江|^贵州|^四川|^河南|^云南|^重庆|^河北|^东南|^广西|^吉林|^陕西|^山西|"
            r"^内蒙古|^青海|^海南|^宁夏|^甘肃|^厦门"
        ),
    },
    {
        "name": "公网广东台",
        "file": "data/guangdong.m3u",
        "force_group": "广东频道·公网",
        "first": True,
    },
]

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(REPO_ROOT, "aptv-merged.m3u")
STATUS = os.path.join(REPO_ROOT, "data", "status.json")

PROBE_WORKERS = 32
PROBE_TIMEOUT = 12
PROBE_ATTEMPTS = 2

GROUP_ALIAS = {
    "央视备用": "央视频道",
    "央视高清": "央视频道",
    "卫视高清": "卫视频道",
    "卫视备用": "卫视频道",
    "央视": "央视频道",
    "卫视": "卫视频道",
}

# 上游各种杂乱分组统一归位
GROUP_RULES = [
    (r"地方", "地方频道"),
    (r"体育|赛事|足球|篮球|网球", "体育频道"),
    (r"电影|影视|剧场|大片|NewTV|iHOT|SiTV|影院|院线", "电影频道"),
    (r"少儿|卡通|儿童|动漫", "儿童频道"),
    (r"纪录|纪实|探索", "纪录频道"),
    (r"音乐|演唱会", "音乐频道"),
    (r"春晚", "历年春晚"),
    (r"4K|8K|超高清", "4K/8K频道"),
    (r"央视|CCTV", "央视频道"),
    (r"卫视", "卫视频道"),
    (r"解说", "解说频道"),
]

GROUP_MAP = {
    "央视IPV4": "央视频道",
    "央视IPV6": "央视频道",
    "央视频道": "央视频道",
    "卫视IPV4": "卫视频道",
    "卫视IPV6": "卫视频道",
    "卫视频道": "卫视频道",
    "4K8K频道": "4K/8K频道",
    "春晚频道": "历年春晚",
    "更新时间": "",
}

GROUP_ORDER = [
    "央视频道",
    "卫视频道",
    "广东频道·公网",
    "广东频道·电信",
    "4K/8K频道",
    "电影频道",
    "体育频道",
    "历年春晚",
    "纪录频道",
    "儿童频道",
    "音乐频道",
    "地方频道",
    "数字频道",
    "解说频道",
    "其他",
    "备用·待验证",
    "备用·仅IPv6",
]

GD_RE = re.compile(
    "广东|广州|深圳|珠海|汕头|佛山|韶关|湛江|肇庆|江门|茂名|惠州|梅州|汕尾|河源|阳江|清远|东莞|中山|潮州|揭阳|云浮|番禺|增城|顺德|南海"
)

GLOBAL_SKIP = re.compile(
    r"支持作者|打赏|赞助|捐赠|广告|公告|测试|示例|咪咕|移动直播|移动魔百和|"
    r"CGTN|中国国际电视台|国际频道|外语|CCTV-?4K|CCTV-?8K",
    re.I,
)

HEADER = (
    '#EXTM3U x-tvg-url="https://epg.aptv.app/pp.xml.gz,https://epg.aptv.app/xml,'
    'http://epg.51zmt.top:8000/e.xml" catchup="append" '
    'catchup-source="?playseek=${(b)yyyyMMddHHmmss}-${(e)yyyyMMddHHmmss}"'
)


def fetch(urls, timeout=30):
    last = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (APTV-Merger)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            last = exc
    raise RuntimeError(f"所有地址均失败: {last}")


def attr(line, name):
    m = re.search(name + r'="([^"]*)"', line)
    return m.group(1) if m else ""


def parse(text, src_rank, force_group=None, skip=None):
    lines = text.splitlines()
    items = []
    for i, line in enumerate(lines):
        if not line.startswith("#EXTINF"):
            continue
        url = ""
        vlc_ua = ""
        for nxt in lines[i + 1:]:
            nxt = nxt.strip()
            if not nxt:
                continue
            if nxt.startswith("#EXTINF"):
                break
            if nxt.startswith("#EXTVLCOPT"):
                m = re.search(r"http-user-agent=(\S+)", nxt)
                if m:
                    vlc_ua = m.group(1)
                continue
            if nxt.startswith("#"):
                continue
            url = nxt
            break
        if not re.match(r"^https?://", url):
            continue
        name = re.sub(r"^#EXTINF:[^,]*,\s*", "", line).strip()
        if not name or "更新时间" in name:
            continue
        if GLOBAL_SKIP.search(name):
            continue
        if skip and re.search(skip, name):
            continue
        group = force_group or GROUP_MAP.get(attr(line, "group-title"), attr(line, "group-title"))
        if not group:
            continue
        items.append(
            {
                "name": name,
                "group": group,
                "logo": attr(line, "tvg-logo"),
                "tvg_id": attr(line, "tvg-id"),
                "tvg_name": attr(line, "tvg-name"),
                "ua": attr(line, "http-user-agent") or vlc_ua,
                "url": url,
                "src": src_rank,
            }
        )
    return items


def quality(name):
    n = name.upper()
    if re.search(r"8K|4K|UHD", n):
        return 60
    if re.search(r"超清|蓝光|1080|FHD|高清|HD", n):
        return 50
    if re.search(r"720", n):
        return 40
    if re.search(r"标清|SD|576|480", n):
        return 10
    return 30


def base_key(name):
    n = name.upper().strip()
    # 央视统一成 CCTV+数字，避免「CCTV1」「CCTV-1 综合」「央视一套」重复
    m = re.match(r"^(CCTV|央视)[\-\s]?(\d{1,2})(\+|PLUS)?", n)
    if m:
        return f"CCTV{int(m.group(2))}" + ("PLUS" if m.group(3) else "")
    n = re.sub(r"（[^）]*）|\([^)]*\)|\[[^\]]*\]", "", n)
    n = re.sub(
        r"8K|4K|UHD|FHD|HD|SD|1080P?|720P?|576P?|480P?|超高清|超清|高清|标清|蓝光|"
        r"IPV4|IPV6|备用|线路\d*",
        "",
        n,
    )
    return re.sub(r"[\s\-_·.、|/]+", "", n)


def probe(url, _retry=True):
    """返回 alive / dead / unknown

    alive   : 明确取到内容
    dead    : 明确被拒（4xx/5xx、连接被拒、域名解析失败）
    unknown : 超时等不确定情况——多为运营商或地域限制，不能据此判死
    """
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (AppleTV; APTV)",
                "Range": "bytes=0-4095",
                "Accept": "*/*",
            },
        )
        with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT) as resp:
            code = resp.getcode()
            if code not in (200, 206):
                return "dead"
            head = resp.read(4096)
        if not head:
            return "unknown"
        ok = (b"#EXTM3U" in head) or (b"m3u8" in head) or (b".ts" in head) or head[:1] == b"\x47"
        return "alive" if ok else "unknown"
    except urllib.error.HTTPError:
        return "dead"
    except urllib.error.URLError as exc:
        reason = str(getattr(exc, "reason", exc))
        if "Name or service" in reason or "No address" in reason or "refused" in reason:
            return "dead"
        if _retry:
            return probe(url, _retry=False)
        return "unknown"
    except Exception:
        if _retry:
            return probe(url, _retry=False)
        return "unknown"


IPV6_ALLOW = ("240e",)  # 240e=电信；2409=移动、2408=联通，跨网无法访问


def is_ipv6_usable(url):
    m = re.search(r"//\[([0-9a-fA-F:]+)\]", url)
    if not m:
        return True
    return m.group(1).lower().startswith(IPV6_ALLOW)


def is_ipv6(url):
    """判断线路是否为 IPv6 直连地址"""
    m = re.search(r"//\[([0-9a-fA-F:]+)\]", url)
    return bool(m)


STATE_RANK = {"alive": 0, "unknown": 1, "dead": 2, "ipv6": 3}


CN_NAMES = {
    1: "综合", 2: "财经", 3: "综艺", 4: "中文国际", 5: "体育", 6: "电影",
    7: "国防军事", 8: "电视剧", 9: "纪录", 10: "科教", 11: "戏曲",
    12: "社会与法", 13: "新闻", 14: "少儿", 15: "音乐", 16: "奥林匹克",
    17: "农业农村",
}


def norm_cctv(name):
    """把各种写法统一成 CCTV-1 综合 这种格式"""
    n = name.upper().strip()
    m = re.match(r"^CCTV[\s\-]*?(\d{1,2})\s*(\+|PLUS)?", n)
    if not m:
        return None
    num = int(m.group(1))
    if num < 1 or num > 17:
        return None
    suffix = "+" if m.group(2) else ""
    if num == 5 and suffix:
        return "CCTV-5+ 体育赛事"
    return f"CCTV-{num}{suffix} {CN_NAMES.get(num, '综合')}"


def sort_key(item):
    group = item["group"]
    gidx = GROUP_ORDER.index(group) if group in GROUP_ORDER else 99
    srank = STATE_RANK.get(item.get("state", "unknown"), 1)
    # 央视频道严格按频道号排，不受可用性影响
    m = re.match(r"CCTVV?(\d+)", re.sub(r"[\s\-]", "", item["group_name"]), re.I)
    if m:
        return (gidx, 0, 0, int(m.group(1)), item["name"])
    if "卫视" in group:
        return (gidx, 0, 1, 0, item["name"])
    return (gidx, srank, 2, 0, item["name"])


def build():
    all_items = []
    order = sorted(enumerate(SOURCES), key=lambda p: (0 if p[1].get("first") else 1, p[0]))
    for rank, src in order:
        print(f"[抓取] {src['name']}")
        try:
            if src.get("file"):
                with open(os.path.join(REPO_ROOT, src["file"]), encoding="utf-8") as fh:
                    text = fh.read()
            else:
                text = fetch(src["urls"])
        except Exception as exc:  # noqa: BLE001
            print(f"  跳过（{exc}）")
            continue
        items = parse(text, rank, src.get("force_group"), src.get("skip"))
        print(f"  {len(items)} 条")
        all_items.extend(items)

    DROP_GROUPS = {"历年春晚", "体育频道", "数字频道", "解说频道"}
    MAX_CANDS = 4

    # 大源里无法归类到已知分组的条目直接丢弃，避免污染“其他”
    bulk_ranks = {i for i, src in enumerate(SOURCES) if src["name"] in ("zbefine/iptv", "iptv-org/cn", "best-fan/iptv-sources", "kimwang1978/collect-txt")}

    # 归组后按频道聚合，保留全部候选线路
    chans = {}
    for item in all_items:
        group = GROUP_ALIAS.get(item["group"], item["group"])
        if group not in GROUP_ORDER and not group.startswith("备用"):
            mapped = None
            for pat, target in GROUP_RULES:
                if re.search(pat, group, re.I):
                    mapped = target
                    break
            group = mapped or "其他"
        if group in ("地方频道", "其他") and GD_RE.search(item["name"]):
            group = "广东频道·公网"
        if group in DROP_GROUPS:
            continue
        if group != "央视频道" and re.search(
            r"纪实|纪录片|纪录频道|Discovery|求索纪录|全纪实|金鹰纪实|国家地理", item["name"], re.I
        ):
            group = "纪录频道"
        if group in ("纪录频道", "纪录", "记录频道"):
            if re.search(r"纪实|纪录|记录|Discovery|求索|全纪实|金鹰|国家地理|NATIONAL GEO", item["name"], re.I):
                group = "纪录频道"
            else:
                group = "地方频道"
        if group == "其他" and re.search(
            r"浙江|江苏|山东|湖南|湖北|河南|河北|四川|福建|安徽|江西|辽宁|吉林|黑龙江|陕西|山西|云南|贵州|广西|内蒙古|新疆|甘肃|宁夏|青海|西藏|海南|北京|上海|天津|重庆",
            item["name"],
        ):
            group = "地方频道"
        if group == "其他" and item["src"] in bulk_ranks:
            continue
        if item["name"].startswith("CHC"):
            group = "电影频道"
        if group == "央视频道":
            fixed = norm_cctv(item["name"])
            if fixed:
                item["name"] = fixed
            elif re.match(r"^CETV[\s\-]?[14]$", item["name"].upper().strip()):
                item["name"] = item["name"].upper().replace(" ", "").replace("CETV-", "CETV-")
                item["name"] = "CETV-" + item["name"][-1]
            else:
                continue  # 只保留 CCTV-1~17、CCTV-5+ 与 CETV-1/4
        item["group"] = group
        key = (group, base_key(item["name"]))
        chans.setdefault(key, []).append(item)

    for key, cands in list(chans.items()):
        cands.sort(
            key=lambda c: (
                1 if is_ipv6(c["url"]) else 0,
                -quality(c["name"]),
                0 if c["url"].startswith("https://") else 1,
                c["src"],
            )
        )
        v4 = [c for c in cands if not is_ipv6(c["url"])]
        v6 = [c for c in cands if is_ipv6(c["url"]) and is_ipv6_usable(c["url"])]
        chans[key] = v4[: MAX_CANDS - 1] + v6[:1]
    chans = {k: v for k, v in chans.items() if v}
    all_items = [c for cands in chans.values() for c in cands]

    print(f"频道去重后 {len(chans)} 个，候选线路 {len(all_items)} 条")

    # 全局 URL 测活（同一地址只测一次）
    urls = sorted({i["url"] for i in all_items})
    print(f"开始测活 {len(urls)} 条线路…")
    with ThreadPoolExecutor(max_workers=PROBE_WORKERS) as pool:
        results = list(pool.map(probe, urls))
    state = dict(zip(urls, results))
    print(
        f"线路状态：alive {sum(1 for v in state.values() if v == 'alive')} / "
        f"dead {sum(1 for v in state.values() if v == 'dead')} / "
        f"unknown {sum(1 for v in state.values() if v == 'unknown')}"
    )

    kept = []
    stats = {"total_channels": len(chans), "alive_channels": 0, "fallback_channels": 0}
    per_group = {}
    for (group, _), cands in chans.items():
        tier = {"alive": 0, "unknown": 1, "dead": 2}
        cands.sort(
            key=lambda c: (
                1 if is_ipv6(c["url"]) else 0,
                tier.get(state.get(c["url"], "unknown"), 1),
                -quality(c["name"]),
                0 if c["url"].startswith("https://") else 1,
                c["src"],
            )
        )
        best = cands[0]
        best_state = state.get(best["url"], "unknown")
        if is_ipv6(best["url"]):
            stats["ipv6_only"] = stats.get("ipv6_only", 0) + 1
        if best_state == "alive":
            stats["alive_channels"] += 1
        elif best_state == "dead":
            stats["fallback_channels"] += 1
        else:
            stats["unknown_channels"] = stats.get("unknown_channels", 0) + 1
        best = dict(best, group_name=best["name"], state=best_state)
        if not is_ipv6(best["url"]):
            v6 = next(
                (c["url"] for c in cands if is_ipv6(c["url"]) and is_ipv6_usable(c["url"])), ""
            )
            if v6:
                best["alt"] = v6
                best["alt_label"] = "（IPv6 电信）"
            else:
                v4 = next(
                    (
                        c["url"]
                        for c in cands
                        if c["url"] != best["url"]
                        and not is_ipv6(c["url"])
                        and (state.get(c["url"]) != "dead" or best_state == "dead")
                    ),
                    "",
                )
                if v4:
                    best["alt"] = v4
                    best["alt_label"] = "（备用）"
        kept.append(best)
        per_group[best["group"]] = per_group.get(best["group"], 0) + 1

    kept.sort(key=sort_key)

    out = [
        HEADER,
        "#EXT-X-APP APTV",
        "#EXT-X-APTV-TYPE remote",
        "#EXT-X-APTV-LATENCY: FALSE",
    ]
    for item in kept:
        attrs = []
        if item["tvg_name"]:
            attrs.append(f'tvg-name="{item["tvg_name"]}"')
        if item["tvg_id"]:
            attrs.append(f'tvg-id="{item["tvg_id"]}"')
        if item["logo"]:
            attrs.append(f'tvg-logo="{item["logo"]}"')
        if item["ua"]:
            attrs.append(f'http-user-agent="{item["ua"]}"')
        attrs.append(f'group-title="{item["group"]}"')
        out.append(f'#EXTINF:-1 {" ".join(attrs)},{item["name"]}')
        out.append(item["url"])
        if item.get("alt"):
            out.append(f'#EXTINF:-1 {" ".join(attrs)},{item["name"]}{item.get("alt_label", "（备用）")}')
            out.append(item["alt"])

    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")

    stats["groups"] = per_group
    os.makedirs(os.path.dirname(STATUS), exist_ok=True)
    with open(STATUS, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)

    print(f"已写出 {OUTPUT}：{len(kept)} 个频道")
    for group in GROUP_ORDER:
        if group in per_group:
            print(f"  {group}: {per_group[group]}")
    print(f"实测可用 {stats['alive_channels']}，备用兜底 {stats['fallback_channels']}")


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:  # noqa: BLE001
        print(f"执行失败: {exc}", file=sys.stderr)
        sys.exit(1)
