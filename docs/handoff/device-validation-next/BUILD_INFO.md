# BUILD_INFO — codex/helper-exit 576

## 源码与 Git

- 仓库：`iceBear662/iDroid`（fork）
- 工作分支：`codex/helper-exit`
- 工作提交：`1a2af2e08b6e991bcd9427df22d9661884cb8994`
- 树：`ebd1a7a352840f534580cc43423c75b86f5e0a1f`
- 核对：`git ls-remote fork refs/heads/codex/helper-exit` 与上述提交一致；
  构建前工作树干净。
- 本轮验证分支：`codex/device-validation` 从 `1a2af2e0` 创建，仅追加两个测试
  代码提交 `d5a11172`、`39d41d2f`（见 `REGRESSION.md`）；没有内核改动。
  candidate 由 `1a2af2e0` 的同一棵树构建。

## 同树重建（2026-12-20 13:57–14:00 CST）

按 `.github/workflows/apk.yml` 的 Xcode / Android 两阶段拆分，本机依次成功：

- `scripts/build-camera.sh`、`scripts/build-audio.sh`、`scripts/build-gamepad.sh`、
  `scripts/build-installer.sh`、`scripts/build-dns.sh`、`scripts/build-location.sh`
- `scripts/build.sh`（47 个内核对象 → `build/android/ikernel`）
- `scripts/build-fwprep.sh`
- `scripts/gpu-sources.sh`
  - 输出：reims-vgpu 与 metal2vulkan 匹配 `gpu/patches/...`，
    Mesa 匹配、libadrenotools/PanVK 在固定提交。
- `RVG_COMMITTED_METALLIBS=1 scripts/build-gpu.sh lib bundle host shim`
  - 重建 `libreims_vgpu.so`、三套 Metal bundle、`gpu-host` 与
    `libidroid_vulkan.so` shim，rc=0。
  - 日志：`logs/build-gpu.log`、`logs/gpu-sources.log`。
- 构建阶段日志：`logs/build-kernel.log`、`logs/build-fwprep.log`、
  `logs/build-{camera,audio,gamepad,installer,dns,location}.log`。

### 同树与官方 fallback 说明

候选 builder 将本树产物放进 APK；与官方 1154 比较，构建产物之外只补入了
`lib/arm64-v8a/libvulkan_freedreno.so`（Turnip/Mesa 驱动，源树里没有它的
build target 输出；Mac 没有 Linux Mesa 管线）。我检查了官方 1057 和当前
官方 1154 两份 APK 的这个文件，SHA-256 完全相同；为减少旧组件风险，
这份“缺组件 fallback”等价于当前官方 1154。其余 app、ikernel、fwprep、
gpu-host、GPU lib、shim、camera/audio/gamepad/installer/dns/location 等
都来自本树重建产物。没有用旧 575 的宿主组件套新内核。

本机是 Xcode 27.3（CI workflow 配置 27.2），Android SDK platform 37，
Build-Tools **36.0.0**（本机没有 37.0.0；PADLAB 文档的示例命令写 37.0.0）。
NDK 29.0.14206865，JDK 21。此差异已在预检运行前记录。

## 候选、预检与签名

- 候选文件：`PadLab-codex-helper-exit-576-signed.apk`
- versionCode：**576**；versionName：`lab-codex-helper-exit`
- APK SHA-256：`ab6c16cb798886348591c3c4d0a72c30623b03b96f6679347c1fb7e6a7481a27`
- 签名证书 DN：`CN=PadLab Local Development`
- 签名证书 SHA-256：`3f896473784216d97bde81d6f879373c5e883f7b6b4ad0be7ffd6111893b9b9b`
- 预检：`scripts/check-padlab-apk.py --build-tools .../build-tools/36.0.0`
  对 575 baseline 与 576 candidate 运行，rc=0：
  `Preflight passed for dev.pad4pro.lab 575 -> 576`。
  - 预检输出中的关键 hash：
    - `libikernel.so` = `511dedc7bf26fef1364384df402b21de5ac39c8e92ae8523650eb66ffef3cdfc`
    - `libidroid_vulkan.so` = `c05f3cd9b8cd4561b350d85a684105d45c7aa3fa9b74af524e1862d6dc3724ad`
    - `libreims_vgpu.so` = `2c14df4c130136c698d211fd83c4ae8e36c3703a457f01bff4f96052c18a006d`
    - `libfwprep.so` = `e57ba9fa06b4b2ce9916e4db1f583c29aea608b4afcb58c99298b47085c6baa4`
  - 完整预检日志：`logs/preflight-576.log`。

构建产物 hash：

| 产物 | SHA-256 |
|---|---|
| `build/android/ikernel` | `511dedc7bf26fef1364384df402b21de5ac39c8e92ae8523650eb66ffef3cdfc` |
| `build/android/fwprep` | `e57ba9fa06b4b2ce9916e4db1f583c29aea608b4afcb58c99298b47085c6baa4` |
| `build/gpu/host/bin/gpu-host`（未 strip） | `5932c4a8fba92ad447586f5d14f301dd14598693f3f376fadf4355d31068903c` |
| `build/gpu/driver/libidroid_vulkan.so` | `c05f3cd9b8cd4561b350d85a684105d45c7aa3fa9b74af524e1862d6dc3724ad` |

`build/android/ikernel`、APK 中的 `libikernel.so` 与冷启动后实际运行的
ikernel 哈希三者一致：`511dedc7…`（见 REGRESSION 的运行身份记录）。
构建时间与输入见 `logs/build-candidate-576.log`；该日志中的本地主机路径已脱敏。

## 安装前状态与回退

- 设备：OPD2409，Android 16（SDK 36），USB device serial（已脱敏）。
- 安装前 PadLab：575 / `lab-codex-stable`；数据 inode `1280068`。
- 安装前官方 `dev.idroid.panel`：1154 / `0.10-193-gab9709a`，未改。
- 旧 APK 回退副本：`PadLab-codex-stable-575-rollback.apk`，
  SHA-256 `121198600b81caf20f71b6c0039651e8cf5f048261dafafa65bcb1b82d5a1a7c`。
- 轻量数据备份（本地忽略目录）`pre-install-backup.tar`，SHA-256
  `b274f0c4a40eb8a26c50edd057069689e8478c06e523c0c4a50ece1bab2c0d26`，
  821 MiB：shared_prefs、`ikernel.args`、launchd plist、LaunchDaemons、
  idroid cache、reims-graphics bundle、iDroidAudio driver、MediaCapture、
  HIToolbox、zsh 配置、`usr/libexec` 等。
  没有全量复制 56 GiB `files/mac`（磁盘总量）；升级是同签名 in-place，
  不卸载、不 clear，回退用 575 APK + 保留的数据。回退是降级，需允许降级安装。
- 安装命令：`adb install -r PadLab-codex-helper-exit-576-signed.apk`（成功）。
  之后 575 → 576 的 `runtime_regression` 与检查均在此数据上运行。

## 实际运行身份

冷启动登录后，Android 外壳 PID 的 `libikernel.so` 子进程（如 `/proc/17206/exe`）
SHA-256 = `511dedc7…`，与 `build/android/ikernel` 及 APK 内
`lib/arm64-v8a/libikernel.so` 相同。575 APK 的该文件是 `90177ab5…`，不同。
版本号仍为 576 / `lab-codex-helper-exit`，官方 1154，数据 inode 1280068。
`CHSIntentReference` 在启动日志中计数为 0。

## 测试用源码版本说明

之后为定位两个失败，临时构建了 577/578 诊断 APK（只加了
`close_unlisted` 日志），并成功复现后用 `adb install -r -d` 恢复正式 576。
这些诊断包不在结果中，也不在本次上传材料中；正式 576 的 10 轮回归是在
恢复 576 之后完成的。

## 后续回退（14:49）

用户报告 576 上 ChatGPT 打不开；复测在 576 上 `open -a ChatGPT` 后主进程
434 持续运行但白屏约 40 秒。为恢复使用，已用同签名 `adb install -r -d`
回退到已验证的 **575 `lab-codex-stable`** 并登录；数据 inode 1280068、
`firstInstallTime` 保持，官方 1154 未动。575 上 `open -a ChatGPT` 15 秒内
恢复原登录会话；575 当前 `ikernel.log` 的 guest fault/signal 11 均为 0。
**当前设备状态：PadLab 575，官方 1154；候选 576 未标 stable。**

## 修复候选 577（15:09）

- 修复源：`codex/helper-exit-fix` `1279ba8a`，tree `7f7b05c5`；
  同修复 cherry-pick 到本分支 `e51c9a64`。
- 版本：577 / `lab-codex-helper-exit-fix`；
  APK SHA-256 `e86734e2c84f091884675ffe2342457217fa63da09469963f8b449a399ba4745`；
  kernel SHA-256 `20e54dc48edefb78fec4a4e35a38a87b8f81ea52365e086b09b5c85b5b595747`。
- 安装后数据 inode 1280068、firstInstallTime 保持，官方 1154 未动。
- **当前设备状态：PadLab 577，官方 1154**；修复与验证见 [FIX_577.md](FIX_577.md)。
