![克喵日记](docs/img/banner.svg)

![MCU](https://img.shields.io/badge/MCU-ESP32--S3-1a1a1a?style=flat-square)
![Board](https://img.shields.io/badge/Board-M5StickS3-1a1a1a?style=flat-square)
![Firmware](https://img.shields.io/badge/Firmware-Arduino-00979D?style=flat-square)
![Web UI](https://img.shields.io/badge/Web%20UI-zero%20deps-C9A227?style=flat-square)

照片拍完就往相册里一放，基本不会再看第二眼。所以给 M5StickS3 做了只猫：每天把一张照片分享给它，它盖个章、编上号，日子久了连你连着几天来都记得。

它不铲屎、不喂粮，只收照片。

## 它是怎么转起来的

手机打开板子发出来的网页，选中照片、点盖章；板子计数、存盘、播动画，把编号还回页面，照片带着章和 No.N 落进手机的留影里。

```mermaid
flowchart LR
    P["手机浏览器<br/>克喵日记"] -->|"POST /stamp"| B["板子 · WebServer"]
    B --> J["journal::stamp<br/>计数 · 连签 · 里程碑"]
    J --> N[("NVS<br/>断电不丢")]
    J --> U["屏幕动画 · 音效<br/>庆祝 / 解锁 / 臭脸"]
    B -->|"JSON：total · streak · unlock"| P
    P --> S["照片盖章 + No.N<br/>存相册 · 进留影"]
```

网页没有服务器、没有构建步骤，它被编译进固件，由板子自己以 HTTP 发出来。

## 手上和板上各有什么

| | |
|---|---|
| **盖章计数** | 手机网页或板子按键，两个入口都记同一本账；在线时照片带 No.N，离线也能收录（不编号） |
| **连签与历史** | 连续天数、最长连签、最近 30 天柱状图；NVS 持久化，电池拔了也不丢 |
| **洗照片** | 摇两下板子（600ms 内两次抖动，3 秒冷却），拍立得从「正在冲洗…」慢慢显影到「洗好啦！」 |
| **成长解锁** | 10 / 50 / 200 / 500 / 1000 张，五档各解锁一个新姿态 |
| **庆祝与脾气** | 连签 3 / 7 / 30 天专属庆祝；深夜**追加**盖章会摆臭脸（当天第一次打卡是庆祝） |
| **手机网页** | 单页零依赖，盖章前的预览就是最终效果；留影里每天会随机挑一张照片，让克喵凑个合影 |
| **双页 UI** | 首页看猫和计数，B 键切统计页；A 键盖章，长按撤销 |

## 板子里装了什么

```mermaid
flowchart TB
    INO["kemiao_journal.ino<br/>主循环 · 按键 · 盖章编排"]
    INO --> CLOCK["clock<br/>NTP 校时 · 日期"]
    INO --> JOURNAL["journal<br/>计数 / 连签纯逻辑"]
    INO --> STORE["store<br/>NVS 持久化"]
    INO --> HIST["history<br/>30 天记录"]
    INO --> UI["ui<br/>135×240 双页 UI"]
    INO --> SOUND["sound<br/>I2S 小音效"]
    INO --> MOTION["motion<br/>双摇检测"]
    INO --> NET["net<br/>WiFi · WebServer"]
    NET --> PAGE["web_page.h<br/>克喵日记（编译进固件）"]
    MAKE["tools/make_page.py"] -.生成.-> PAGE
```

## 省电这件事

屏幕和网络是两套独立的时间表：屏幕熄了，网页还能开；网页十分钟没人看，WiFi 才断。

```mermaid
stateDiagram-v2
    state "亮屏" as Awake
    state "调暗" as Dim
    state "熄屏 · 服务还在" as Off
    [*] --> Awake
    Awake --> Dim: 10 秒没操作
    Dim --> Off: 一共 60 秒没操作
    Off --> Awake: 按键 / 摇一摇 / 网页来请求
```

```mermaid
stateDiagram-v2
    state "WiFi 离线" as NO
    state "WiFi 在线" as YES
    [*] --> NO: 上电
    NO --> YES: 按任意键
    YES --> NO: 电池供电 · 10 分钟没有网页请求
    YES --> YES: 插着电就一直在线
```

电量告急（低于 15%）会先叫一声提醒，然后照常干活。

## 硬件

| 部件 | 型号 |
|---|---|
| 主控 | M5StickS3（ESP32-S3，8MB Flash，PSRAM OPI） |
| 屏幕 | 1.14 英寸 135×240 TFT，竖屏 |
| 体感 | BMI270 六轴（双摇靠它） |
| 声音 | 内置 I2S 小喇叭 |
| 电池 | 250mAh，USB-C 充电，磁吸背板 |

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

手机端：板子和手机连同一个 WiFi（手机开热点给板子也行），屏幕底部会显示拿到的 IP，浏览器打开 `http://<IP>/` 就是克喵日记。

## 目录

```
kemiao_journal/   固件；sprites.h、web_page.h 是生成物，别手改
tools/            素材管线与网页生成（PIL / numpy）
docs/             设计文档、实现计划、README 用图
```

改网页的流程：改 `tools/make_page.py` → 跑一次生成 `web_page.h` → 编译烧录。

## 说明

- WiFi 凭据、个人照片素材和成片视频都不在仓库里（见 `.gitignore`）
- 猫贴纸、印章是用自己的表情包素材裁的，仅供学习参考
