# 个人 IPTV 订阅（自用）

个人测试用途，仅收集公开可访问的流地址。

- 订阅地址（推荐，实时生效）：`https://gh-proxy.com/https://raw.githubusercontent.com/cyy153/IPTV/main/aptv-merged.m3u`
- 备用地址（jsDelivr，有 12 小时缓存，可能滞后）：`https://cdn.jsdelivr.net/gh/cyy153/IPTV@main/aptv-merged.m3u`
- 适配播放器：APTV（Apple TV / iOS）、TiviMate 等支持 M3U 的播放器

## 工作方式

1. 每天北京时间 04:00 抓取多个公开源，按频道名归并
2. 对每条线路做可用性探测，**每个频道自动挑选一条可用的、画质最高的线路**
3. 优先 4K/高清，其次 https，最后按来源优先级
4. 探测不到可用线路的频道不会删除，统一放进「备用·待验证」分组
5. 排序规则：央视按频道号、卫视靠前、其余按名称，分组顺序固定

## 内容说明

本项目只做一件事：把若干公开可访问的 m3u 列表抓下来，合并、测活、整理分组，输出一个订阅文件。

- 不托管、不转码、不存储任何音视频内容，列表中仅有文字形式的流地址
- 所有频道版权归原权利人所有，本项目仅用于个人测试与学习，请勿用于商业用途或公开传播
- 流地址随时可能失效，脚本每日自动重建并重新挑选可用线路
- 探测在云端节点执行，地域或运营商限制会造成误判，被误判的频道会落到「备用·待验证」

## 上游来源

| 来源 | 说明 |
| --- | --- |
| [Kimentanm/aptv](https://github.com/Kimentanm/aptv) | 央视、卫视，带回看参数 |
| [vbskycn/iptv](https://github.com/vbskycn/iptv) | 央卫、电影、纪录、地方台 |
| [fanmingming/live](https://github.com/fanmingming/live) | 央卫精选、IPv6 源 |
| [imDazui/Tvlist-awesome-m3u-m3u8](https://github.com/imDazui/Tvlist-awesome-m3u-m3u8) | 广东本地台 |
| `data/guangdong.m3u` | 公网实测可用的广东本地台，手动整理 |

## 分组

央视频道 / 卫视频道 / 广东频道·公网 / 广东频道·电信 / 4K·8K频道 / 电影频道 / 历年春晚 / 纪录频道 / 儿童频道 / 音乐频道 / 地方频道 / 数字频道 / 解说频道 / 备用·待验证

## 目录结构

```
scripts/merge.py                 抓取、合并、测活、排序、保留高清
.github/workflows/update.yml     每天定时执行
data/guangdong.m3u               公网可用的广东台
data/status.json                 每次构建的统计结果
aptv-merged.m3u                  生成结果（自动提交）
```
