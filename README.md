# 个人 IPTV 订阅（自用）

个人测试用途，仅收集公开可访问的流地址。

- 订阅地址（推荐，实时生效）：`https://gh-proxy.com/https://raw.githubusercontent.com/cyy153/IPTV/main/aptv-merged.m3u`
- 备用地址（jsDelivr，有 12 小时缓存，可能滞后）：`https://cdn.jsdelivr.net/gh/cyy153/IPTV@main/aptv-merged.m3u`
- 适配播放器：APTV（Apple TV / iOS）、TiviMate 等支持 M3U 的播放器
- 更新方式：每天北京时间 04:00 自动抓取上游、合并去重、优先保留高清线路，提交后自动刷新 CDN 缓存

## 内容说明

本项目只做一件事：把若干公开可访问的 m3u 列表抓下来，合并、去重、整理分组，输出一个订阅文件。

- 不托管、不转码、不存储任何音视频内容，列表中仅有文字形式的流地址
- 所有频道版权归原权利人所有，本项目仅用于个人测试与学习，请勿用于商业用途或公开传播
- 流地址随时可能失效，上游变动后由脚本每日自动重建
- 部分频道（尤其广东频道分组）依赖广东省内电信网络，其他网络下可能无法播放

## 上游来源

| 来源 | 说明 |
| --- | --- |
| [Kimentanm/aptv](https://github.com/Kimentanm/aptv) | 央视、卫视，带台标与回看参数 |
| [vbskycn/iptv](https://github.com/vbskycn/iptv) | 央卫、电影、纪录、地方台，每日更新 |
| [imDazui/Tvlist-awesome-m3u-m3u8](https://github.com/imDazui/Tvlist-awesome-m3u-m3u8) | 广东本地台（需广东省内电信网络） |
| `data/guangdong.m3u` | 公网实测可用的广东本地台，手动整理 |

## 分组

央视频道 / 卫视频道 / 广东频道 / 广东频道·公网 / 4K·8K频道 / 电影频道 / 历年春晚 / 纪录频道 / 儿童频道 / 音乐频道 / 地方频道 / 数字频道 / 解说频道

- **广东频道**：来自广东电信 IPTV 列表，需广东省内电信宽带才能播放
- **广东频道·公网**：实测在普通公网可播放的广东本地台，无需电信网络

## 目录结构

```
scripts/merge.py                 抓取、合并、去重、保留高清
.github/workflows/update.yml     每天定时执行
aptv-merged.m3u                  生成结果（自动提交）
```
