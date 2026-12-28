#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取上游直播源，合并去重并优先保留高画质线路，生成 aptv-merged.m3u

个人测试用途，仅收集公开可访问的流地址。
"""

import re
import os
import sys
import urllib.request

# 上游源：urls 依次尝试（直连失败自动回退到镜像）
# force_group 为 None 时沿用原列表分组；skip 用于过滤与主列表重复的频道
SOURCES = [
    {
        "name": "Kimentanm/aptv",
        "urls": [
            "https://raw.githubusercontent.com/Kimentanm/aptv/master/m3u/iptv.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/Kimentanm/aptv/master/m3u/iptv.m3u",
        ],
        "force_group": None,
        "skip": None,
    },
    {
        "name": "vbskycn/iptv",
        "urls": [
            "https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
        ],
        "force_group": None,
        "skip": None,
    },
    {
        "name": "imDazui/广东IPTV",
        "urls": [
            "https://raw.githubusercontent.com/imDazui/Tvlist-awesome-m3u-m3u8/master/m3u/%E5%B9%BF%E4%B8%9Ciptv.m3u",
            "https://gh-proxy.com/https://raw.githubusercontent.com/imDazui/Tvlist-awesome-m3u-m3u8/master/m3u/%E5%B9%BF%E4%B8%9Ciptv.m3u",
        ],
        "force_group": "广东频道",
        # 央视、卫视、课堂点播类已在主列表或不适合直播观看，这里只留广东本地台
        "skip": (
            r"^CCTV|课堂|卫视$|^东方|^上海|^天津|^北京|^湖南|^浙江|^江苏|^安徽|^山东|^江西|^湖北|^辽宁|"
            r"^黑龙江|^贵州|^四川|^河南|^云南|^重庆|^河北|^东南|^广西|^吉林|^陕西|^山西|"
            r"^内蒙古|^青海|^海南|^宁夏|^甘肃|^厦门"
        ),
    },
    {
        # 公网可访问的广东本地台，由本地实测后整理，见 data/guangdong.m3u
        "name": "公网广东台",
        "file": "data/guangdong.m3u",
        "force_group": "广东频道·公网",
        "skip": None,
        # 优先处理：同一流地址若多个源都有，保留到「广东频道·公网」分组
        "first": True,
    },
]

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "aptv-merged.m3u")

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
    "广东频道",
    "广东频道·公网",
    "4K/8K频道",
    "电影频道",
    "历年春晚",
    "纪录频道",
    "儿童频道",
    "音乐频道",
    "地方频道",
    "数字频道",
    "解说频道",
    "其他",
]

# 广东省内地市台关键词，用于把散落在地方频道里的广东台归入「广东频道」
GD_RE = re.compile(
    "广东|广州|深圳|珠海|汕头|佛山|韶关|湛江|肇庆|江门|茂名|惠州|梅州|汕尾|河源|阳江|清远|东莞|中山|潮州|揭阳|云浮|番禺|增城|顺德|南海"
)

HEADER = (
    '#EXTM3U x-tvg-url="https://epg.aptv.app/pp.xml.gz,https://epg.aptv.app/xml,'
    'http://epg.51zmt.top:8000/e.xml" catchup="append" '
    'catchup-source="?playseek=${(b)yyyyMMddHHmmss}-${(e)yyyyMMddHHmmss}"'
)


def fetch(urls, timeout=30):
    last_err = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (APTV-Merger)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            print(f"  下载成功 {url} ({len(raw)} 字节)")
            return raw.decode("utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"  下载失败 {url} -> {exc}")
    raise RuntimeError(f"所有地址均失败: {last_err}")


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
        for nxt in lines[i + 1:]:
            nxt = nxt.strip()
            if not nxt:
                continue
            if nxt.startswith("#"):
                break
            url = nxt
            break
        if not url or not re.match(r"^(https?|rtmp|rtsp)://", url):
            continue

        name = re.sub(r"^#EXTINF:[^,]*,\s*", "", line).strip()
        if "更新时间" in name:
            continue
        if skip and re.search(skip, name):
            continue

        group = force_group or GROUP_MAP.get(attr(line, "group-title"), attr(line, "group-title"))
        if not group:
            continue
        if group in ("地方频道", "其他") and GD_RE.search(name):
            group = "广东频道"

        items.append(
            {
                "name": name,
                "group": group,
                "logo": attr(line, "tvg-logo"),
                "tvg_id": attr(line, "tvg-id"),
                "tvg_name": attr(line, "tvg-name"),
                "ua": attr(line, "http-user-agent"),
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
    if re.search(r"720|超高清", n):
        return 40
    if re.search(r"标清|SD|576|480", n):
        return 10
    return 30


def base_key(name):
    n = name.upper()
    n = re.sub(r"（[^）]*）|\([^)]*\)|\[[^\]]*\]", "", n)
    n = re.sub(
        r"8K|4K|UHD|FHD|HD|SD|1080P?|720P?|576P?|480P?|超高清|超清|高清|标清|蓝光|"
        r"IPV4|IPV6|备用|线路\d*",
        "",
        n,
    )
    return re.sub(r"[\s\-_·.、|/]+", "", n)


def sort_key(item):
    group = item["group"]
    idx = GROUP_ORDER.index(group) if group in GROUP_ORDER else 99
    return (idx, group, item["name"])


def build():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    all_items = []
    order = sorted(
        enumerate(SOURCES), key=lambda pair: (0 if pair[1].get("first") else 1, pair[0])
    )
    for rank, src in order:
        print(f"抓取上游 #{rank + 1} {src['name']}")
        if src.get("file"):
            with open(os.path.join(repo_root, src["file"]), encoding="utf-8") as fh:
                text = fh.read()
        else:
            text = fetch(src["urls"])
        all_items.extend(parse(text, rank, src["force_group"], src["skip"]))

    print(f"解析合计 {len(all_items)} 条")

    seen_url = set()
    best = {}
    for item in all_items:
        if item["url"] in seen_url:
            continue
        seen_url.add(item["url"])

        score = quality(item["name"])
        if item["url"].startswith("https://"):
            score += 2

        key = (item["group"], base_key(item["name"]))
        old = best.get(key)
        if old is None or score > old[0] or (score == old[0] and item["src"] < old[1]["src"]):
            best[key] = (score, item)

    kept = [v[1] for v in best.values()]
    kept.sort(key=sort_key)
    print(f"去重保优后 {len(kept)} 条")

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

    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")

    stats = {}
    for item in kept:
        stats[item["group"]] = stats.get(item["group"], 0) + 1
    print(f"已写出 {OUTPUT}")
    for group in GROUP_ORDER:
        if group in stats:
            print(f"  {group}: {stats[group]}")


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:  # noqa: BLE001
        print(f"执行失败: {exc}", file=sys.stderr)
        sys.exit(1)
