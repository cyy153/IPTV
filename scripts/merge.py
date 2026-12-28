#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取两个上游直播源，合并去重并优先保留高画质线路，生成 aptv-merged.m3u"""

import re
import os
import sys
import urllib.request

# 上游源（第一项为 GitHub 直连，第二项为加速镜像，直连失败时自动回退）
SOURCES = [
    [
        "https://raw.githubusercontent.com/Kimentanm/aptv/master/m3u/iptv.m3u",
        "https://gh-proxy.com/https://raw.githubusercontent.com/Kimentanm/aptv/master/m3u/iptv.m3u",
    ],
    [
        "https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
        "https://gh-proxy.com/https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
    ],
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

HEADER = (
    '#EXTM3U x-tvg-url="https://epg.aptv.app/pp.xml.gz,https://epg.aptv.app/xml,'
    'http://epg.51zmt.top:8000/e.xml" catchup="append" '
    'catchup-source="?playseek=${(b)yyyyMMddHHmmss}-${(e)yyyyMMddHHmmss}"'
)


def fetch(urls, timeout=30):
    """依次尝试多个地址，返回第一个成功下载的文本"""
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


def parse(text, src_rank):
    """把 m3u 文本解析为条目列表"""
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
        group = attr(line, "group-title")
        group = GROUP_MAP.get(group, group)
        if not group or "更新时间" in name:
            continue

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
    """画质评分，数字越大越优先"""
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
    """频道名归一化，用于识别同一个台"""
    n = name.upper()
    n = re.sub(r"（[^）]*）|\([^)]*\)|\[[^\]]*\]", "", n)
    n = re.sub(
        r"8K|4K|UHD|FHD|HD|SD|1080P?|720P?|576P?|480P?|超高清|超清|高清|标清|蓝光|"
        r"IPV4|IPV6|备用|线路\d*",
        "",
        n,
    )
    n = re.sub(r"[\s\-_·.、|/]+", "", n)
    return n


def sort_key(item):
    group = item["group"]
    idx = GROUP_ORDER.index(group) if group in GROUP_ORDER else 99
    return (idx, group, item["name"])


def build():
    all_items = []
    for rank, urls in enumerate(SOURCES):
        print(f"抓取上游 #{rank + 1}")
        all_items.extend(parse(fetch(urls), rank))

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

    text = "\n".join(out) + "\n"
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)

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
