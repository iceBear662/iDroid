# PadLab · 独立实验包

从仓库根目录操作。macOS 27.2.1 测试只使用 PadLab 自己的系统与用户目录。禁止将 build/apk/idroid.apk 或上游原包名的本地编译件安装到日用设备。

## 构建与验签

沿用 [现有环境](../../DEV_LOG.md)。初次构建或更换上游版本时，先运行 scripts/pad4pro/build.sh 准备相同版本的内核、GPU、DNS、相机与音频组件。随后在根目录执行

```sh
source scripts/pad4pro/env.sh
python3 scripts/pad4pro/pair.py
python3 scripts/pad4pro/check_lab.py
python3 -m unittest discover -s scripts/pad4pro
```

环境中的 work/pad/sign/official.apk 是本机用 ADB 只读取得的已安装官方 APK，用作包名和证书对照。首次构建创建本地专用 RSA 3072 位密钥。密钥和随机口令仅保存在 Git 忽略的 work/pad/sign，权限 0600。保留这两个文件以沿用相同签名，不要提交或分享。构建输出 build/pad4pro/PadLab.apk。lab.py 使用临时副本处理品牌、清单、快捷方式、Java、JNI 和显示中继。修改前核对上游代码片段，预期不符中止。官方工作树保持原样。

| 项目 | 官方 0.9 | 实验版 |
|---|---|---|
| 包和 Java | dev.idroid.panel | dev.pad4pro.lab |
| 日志 provider、任务 | 官方包名加 .logs 或 .settings | 新包名加同一后缀 |
| 图形与探测 | @dev.idroid.panel.gpu 和 -probe | @dev.pad4pro.lab.gpu 和 -probe |
| 显示通道 | idroid-display | pad4pro-lab-display |
| 面板和音频 | 应用私有目录的 Unix socket | 同一机制（无 TCP 端口） |
| guest 私有目录 | 官方 UID 的 files/mac | 独立 UID 的 files/mac |

## Android 键盘输入（实验）

Lab staging 把 `MacControls` 的 `InputSink` 从 `VISIBLE_PASSWORD` 改为普通文本类型并移除 `NO_SUGGESTIONS`，避免 ColorOS 把字段识别为密码而强制切到 OPlus 安全键盘，同时保留依赖候选建议的中文输入法；ASCII 仍走 HID 键盘。非 ASCII 字符改为通过 macOS Unicode Hex Input 注入（按住 Option 输入 UTF-16 代码单元的十六进制），因此 guest 必须启用并选中 `com.apple.keylayout.UnicodeHexInput`；否则非 ASCII 会变成错误的 Option 组合。可在 guest 内用 helper 的第二个参数设置，例如 `padlab-pinyin status com.apple.keylayout.UnicodeHexInput`、`padlab-pinyin enable com.apple.keylayout.UnicodeHexInput`，结束后 `padlab-pinyin restore com.apple.keylayout.UnicodeHexInput`；不传第二个参数时仍操作原来的 SCIM 目标。2026-12-15 在 OPD2409 的 Lab 测试构建（versionCode 549、`lab-v0.9-ime-test`）上验证：Sogou 中文键盘正常启用；guest 选中 Unicode Hex Input 后，Sogou 候选「你好」实际进入 guest Terminal，ASCII 输入也可用。该测试构建合并了官方 v0.9 release APK 的可选组件；新分支尚未成为正式候选，设备测试后保留了测试包与 UnicodeHexInput 选中状态。详见管理仓库 `reports/alignment-v0.9-android-ime-2026-12-15.md`。

保留内核的原始交换逻辑。实验版不注册 IPA 分享入口、不自动推荐官方升级、不让 guest 改动宿主媒体音量。Android 权限和用户数据不继承。原版 Kernel.killAll 按自身 UID 过滤，实验版在安装后再次核对 UID。安装共存与同时运行是两个问题。两个系统并发的内存压力和音频焦点会使基准失真，测试前应先由用户保存官方会话。

## 独占操作

默认只读。deploy_lab.py check 核对设备、系统用户、空间及签名，安装后额外验证两个 UID、路径和装机 APK SHA-256。未经用户单次独占同意不得运行以下带 --exclusive 的操作。

* deploy_lab.py install --exclusive 只做首次安装，拒绝替换现有包。
* deploy_lab.py stage --exclusive 要求 work/pad/mac-fresh 中已从 Apple 固件核验四个成员。经 USB 直接送往实验版私有目录并比对 SHA-256，使用包内 fwprep 在全新临时目录准备 guest，成功后切换到 root。拒绝覆盖已有系统和设备选择。不会修改 Android 全局设置。
* probe.py launch --lab --exclusive 打开实验版。probe.py logs --lab 仅提取实验版日志。
* probe.py motion --lab --exclusive --direct 在桌面可见且指针可移动时测量 PadLab display。如果直接帧计数未增加，不能将该结果视为直接呈现速度。复制路径需另测，省略 --direct 并检查 copied 计数。不要把两层帧数相加。
* probe.py --lab --exclusive --dock Calculator 需要先确认指针悬停提示。输出至 GPU 连接的时间，窗口是否可见单独确认。

回滚仅在 Git 中撤销对应专项提交。卸载实验包会删除其独立系统与数据，必须单独授权，不能以卸载或清空官方版处理冲突。

## 固件缓存

本机 work/pad/mac-fresh 保留 26B131 的四个解包成员，共约 12.80 GiB。python3 scripts/pad4pro/deploy_lab.py cache 仅在 Mac 上核验文件长度与 ZIP CRC，不接触 USB，也不联网。stage 开始前重复核验，并用本次计算的 SHA-256 对照 Android 端副本。fwprep 完成后清理的是实验包临时目录中的大镜像，P7 副本不受影响。不要执行 git clean -fdx，忽略目录中还有签名密钥。

日常改代码时优先同包名、同签名升级，保留实验包的 files/mac。首次安装脚本拒绝覆盖。切换构建使用下述升级脚本。更换系统构建号应使用新缓存目录，并更新固件对应表。

## 同签名对照与分段计时

pair.py 在临时构建目录生成 PadLab.apk 与 PadLab-control.apk。对照版只恢复 v0.6 的首次无事件交换条件，其他修复保持一致。构建脚本比对 APK 内每个文件，仅允许 libikernel.so 与相应的签名记录存在差异。两者共用实验包 UID 和系统，不能并行安装。

* upgrade_lab.py control 和 upgrade_lab.py upstream 默认只预检。独占且停止实验版后才可追加 --exclusive。校验包名、签名、版本、空间并备份原 APK，更新后复核安装包哈希、两个 UID、实验版 root 和 private/var 的设备号及 inode。只允许同版本或升级。测完切回 upstream。
* guest_state.py 默认只读官方版，--lab 只读实验版。核对 JPEG 选择链接和注册表字段。仅证明文件条件，显示和查询仍须实测。
* color_wait.py 在 Mac 上只编译并验签。--exclusive 在实验版停止且已有 root 时运行独立 guest 测试，分别计时两个颜色属性首次与重复查询，结果不包含属性值。
* boot_watch.py upstream --exclusive 在官方与实验版都停止后启动测试版。control 用于对照版。按设备时钟记录 WindowServer、loginwindow、SecurityAgent、WallpaperAgent、Finder 的进程创建与 GPU 连接观测区间，180 秒或 Finder 出现后结束。不代输密码或截图。屏幕可见时间单独观察，扣除人工等待。
* probe.py 的 Dock 计时保留 tap_s、process_start_s、gpu_last_absent_s 与 gpu_seen_s。读不到同名新进程时不推断创建时间。没有 GPU 记录或没看到窗口时保留失败状态。

所有带 --exclusive 的命令都需要实际授权。以首次准备后的冷启动作为比较对象，首次初始化另记。帧率测试与截图、投屏分开。

## 壁纸实验

当前保留的是 PadLab-wallpaper.apk。原版 PadLab.apk 和对照版仍是上一次实验的构建物。执行 wallpaper.py 需要已验签、摘要匹配的原版，使用低优先级单任务构建。执行 deploy_lab.py check --variant wallpaper 可只读核验安装。升级及冷启动脚本接受 wallpaper 参数，仍须单次独占同意。实验版本和配置回滚见[报告](../../reports/wallpaper.md)。test_layout_mac.py 独立运行上游布局样例，无设备操作。
