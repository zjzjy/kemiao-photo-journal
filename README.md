# 克喵拍照手账

给 M5StickS3 做的一个小东西：一只住在开发板里的猫，收你每天的一张照片。

手机打开板子发出来的网页「克喵日记」，挑一张今天拍的照片分享过去，照片盖上克喵的章、编上号；板子屏幕同步计数。连着几天来会记连签，攒够数还会解锁成长姿态。拍完摇两下板子，照片像拍立得一样在屏幕上慢慢显影。

它不铲屎、不喂粮，只收照片。

## 功能

- 逐张盖章计数（No.N），手机网页盖章和板子按键两条路都行
- 连签天数、累计张数、最近 30 天历史（NVS 持久化，断电不丢）
- 摇两下洗照片：拍立得显影动画 + 摇动音效
- 手机网页：预览 → 盖章两步流，板子在线状态探测，表情包贴纸压在照片角上
- 成长解锁（10/50/200/500/1000 张五档）、统计页、夜间姿态
- 低功耗：电池供电时 10 分钟没网页访问就断开 WiFi，按键唤醒；插充电宝则一直在线

## 硬件

- M5StickS3（ESP32-S3，135×240 竖屏，BMI270 六轴，I2S 喇叭，250mAh 电池）
- USB-C 一根，用于烧录和充电

## 目录

```
kemiao_journal/     Arduino 固件（M5Unified）
tools/              素材管线：表情包贴纸抠图、印章、网页生成、BGM 合成
docs/               设计与实现计划
```

`sprites.h`、`web_page.h` 是生成物，由 `tools/` 里的脚本产出，已直接放进仓库方便编译。

## 编译

```bash
arduino-cli core install esp32:esp32
arduino-cli lib install M5Unified

arduino-cli compile --fqbn esp32:esp32:esp32s3 \
  --board-options "PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,USBMode=hwcdc,CDCOnBoot=cdc" \
  --build-property "build.extra_flags=-mfix-esp32-psram-cache-issue -DCORE_DEBUG_LEVEL=5" \
  kemiao_journal
```

WiFi 凭据：把 `kemiao_journal/config.local.h.example` 复制为 `config.local.h` 填自己的。不填也能跑，只是不校时、没有手机网页。

烧录：长按电源键到绿灯闪烁进下载模式，然后

```bash
arduino-cli compile --upload -p COM5 --fqbn esp32:esp32:esp32s3 \
  --board-options "PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,USBMode=hwcdc,CDCOnBoot=cdc" \
  --build-property "build.extra_flags=-mfix-esp32-psram-cache-issue -DCORE_DEBUG_LEVEL=5" \
  kemiao_journal
```

## 手机端

板子和手机连同一个 WiFi，板子屏幕会显示拿到的 IP，手机浏览器打开 `http://<IP>/` 即可。

## 说明

WiFi 凭据、个人照片素材和成片视频不在仓库里（见 `.gitignore`）。仓库里的猫贴纸、印章是用自己的表情包素材做的，仅供学习参考。
