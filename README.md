![克喵日记](docs/img/banner.svg)

![MCU](https://img.shields.io/badge/MCU-ESP32--S3-1a1a1a?style=flat-square)
![Board](https://img.shields.io/badge/Board-M5StickS3-1a1a1a?style=flat-square)
![Firmware](https://img.shields.io/badge/Firmware-Arduino-00979D?style=flat-square)
![Web UI](https://img.shields.io/badge/Web%20UI-zero%20deps-C9A227?style=flat-square)

照片拍完就躺在相册里，再没人看第二眼。于是给 M5StickS3 认养了只猫——每天把一张照片分享给它，它盖个章、编上号，谁哪天来过，它都记得。

不铲屎、不喂粮、分享照片就行。

## 功能介绍

**桌面上多了个房客**
一块比手心还小的板子，立在桌上。首页是它的大头照，底下写着今日几张、累计几张、连着来了几天，再加一根「距解锁 N 张」的小进度条。闲着会眨眼，深夜会睡觉。

**分享一张照片**
手机浏览器打开板子发出来的「克喵日记」，传一张今天的照片。预览里是什么样，存下来就是什么样。

**盖章，编号**
点下盖章，照片角上压一枚克喵的章，旁边是 No.N。今天第几张、总共第几张，板子和网页同时记一笔；照片存回手机相册，同时进留影。

**摇两下，洗出这张照片**
拍完摇两下板子，屏幕上的拍立得从「正在冲洗…」慢慢显影，像在暗房。两下要在 600ms 内，洗完有 3 秒冷却。

**它都记得**
连续几天来、最长连过几天、最近 7 天和 30 天各拍了几张，按 B 键都能翻出来。存在 NVS 里，电池拔了也不丢。

**克喵的留影**
留影里是全部照片，带 No. 和日期。每天它会从相册里随机挑一张，往角上一趴，凑个合影。

**它是有原则的**
累计 10 / 50 / 200 / 500 / 1000 张，五档各解锁一个新姿态；连签 3 / 7 / 30 天有专属庆祝；深夜追加盖章它会摆臭脸；电量低于 15% 先叫一声再干活。

```mermaid
flowchart LR
    P["手机 · 克喵日记"] -->|"POST /stamp"| B["板子 · WebServer"]
    B --> J["计数 · 连签 · 里程碑"]
    J --> N[("NVS")]
    J --> U["屏幕动画 · 音效"]
    B -->|"编号与统计"| P
    P --> S["照片盖章 + No.N<br/>存相册 · 进留影"]
```

## 使用说明

**板子**

| 操作 | 结果 |
|---|---|
| A 单击 | 盖一张 |
| A 长按 | 撤销今天最后一张 |
| B 单击 | 首页 ⇄ 统计页 |
| B 长按 | 联网校时 |
| 摇两下 | 洗一张照片 |
| 任意键 | 唤醒屏幕 / 唤醒 WiFi |

屏幕从上到下：时间 · 电量 → 克喵 → 今日 N 张 → 累计 · 连续 → 解锁进度 → 联网时的 IP。

**手机网页**

1. 板子和手机连同一个 WiFi；没有共同网络时，手机开个热点给板子
2. 板子屏幕底部出现 IP 后，浏览器打开 `http://<IP>/`
3. 传一张照片 → 预览 → 盖章 → 保存照片；「克喵的留影」里看历史

网页是从板子加载的，板子不在线就打不开；如果盖章那一刻板子掉线，照片仍然收得下，只是不带编号。

**它什么时候睡**

- 插着电：WiFi 一直在线，网页随时能打开
- 用电池：10 分钟没有网页请求就断开 WiFi，按任意键重连
- 屏幕和网络是两套时间表：10 秒调暗、60 秒熄屏，但网页服务还在，有请求会自己亮起来
- 完全没人理：小睡，只认按键和摇一摇

## 把它跑起来

```bash
arduino-cli core install esp32:esp32
arduino-cli lib install M5Unified
```

WiFi 凭据：把 `kemiao_journal/config.local.h.example` 复制成 `config.local.h` 填自己的。不填也能跑——不校时、没有手机网页，其余照常。

编译（Git Bash / PowerShell 均可）：

```bash
arduino-cli compile --fqbn esp32:esp32:esp32s3 \
  --board-options "PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,USBMode=hwcdc,CDCOnBoot=cdc" \
  --build-property "build.extra_flags=-mfix-esp32-psram-cache-issue -DCORE_DEBUG_LEVEL=5" \
  kemiao_journal
```

烧录：长按电源键到绿灯闪烁进入下载模式，把 `--upload -p COM5` 加进上面的命令（端口按实际改）。

## 目录

```
kemiao_journal/   固件；sprites.h、web_page.h 是生成物，别手改
tools/            素材管线与网页生成（PIL / numpy）
docs/             设计文档、实现计划、README 用图
```

网页是编译进固件里的，改网页的流程：改 `tools/make_page.py` → 跑一次生成 `web_page.h` → 编译烧录，板子直接提供新页面。

## 说明

- WiFi 凭据、个人照片素材和成片视频都不在仓库里（见 `.gitignore`）
- 猫贴纸、印章是用自己的表情包素材裁的，仅供学习参考
