# PadLab 实机候选验收

当前交付是源码和测试材料，尚无此候选的签名 APK 或通过记录。575 的结果只能作对照。每轮保存源码 tree、版本号、签名证书指纹、APK SHA-256、设备型号、Android 和客体版本。构建、签名和安装分别进行。

## 构建和安装前

1. 固定 codex/helper-exit 目标提交，记录 git rev-parse 'HEAD^{tree}'。从同一棵源码树构建 ikernel、gpu-host、配套库、客体插件及 Android 外壳。参考 .github/workflows/apk.yml 中的 Xcode 和 Android 两阶段构建。禁止把这次内核单独塞进旧版宿主。打包日志中有缺组件警告时先查原因。
2. 在有 NDK 和目标设备的构建机运行 scripts/test-host.sh，保留完整日志和退出码。先检查编译链接，再确认实际执行了 workqtest、msgtest、memobjtest、shmtest、socktest、fileporttest、iokittest、iosurfacetest、audiolinktest、scalertest。仅 build 模式不代表设备通过。
3. 当前仓库默认包名是官方 dev.idroid.panel。使用 575 原有 PadLab 独立包配置、权限提供者和原签名，不能用默认 APK 覆盖官方版。versionCode 要高于当前安装版本。可信 575 文件的 SHA-256 为 121198600b81caf20f71b6c0039651e8cf5f048261dafafa65bcb1b82d5a1a7c。不要把签名材料放入仓库。
4. 在有 Android Build-Tools 的环境离线检查，替换两个路径。预检只判断静态条件，不能确认来源同树或实际运行正常。

```sh
python3 scripts/check-padlab-apk.py --build-tools "$ANDROID_HOME/build-tools/37.0.0" baseline.apk candidate.apk
```

5. 保存可恢复的 PadLab 数据备份和原 APK，确认恢复方案。安装前完整关闭旧客体及 GPU 宿主，保留独立数据目录，禁止清数据或卸载重装。签名、包名、版本不符即停止。首次安装后冷启动，核对官方包未变化。

## 验收顺序

- 首轮检查桌面、解锁、WidgetKit 显示刷新、应用启动、键盘鼠标及网络。确认 GPU 服务正常且没有重复拉起。查看音量双向更新、切后台、重连、短音频播放。进行视频播放及缩放，观察花屏、绿边、卡死。
- 在客体内保留整个 tests/guest 目录，在该目录运行下列命令。先一轮，再十轮。当前脚本每轮八项，十轮应为 80 个成功状态、Failures 为空、退出码 0。575 仅有六项。

```sh
python3 runtime_regression.py --rounds 1
python3 runtime_regression.py --rounds 10
```

- 两次读取 launchctl print gui/$(id -u)/com.apple.siriactionsd，间隔至少 120 秒，比较 runs、状态及退出原因。手动启动 ChatGPT，连续输入和滚动，退出前后分别在 0、30、120 秒记录进程 PID、PPID、CPU 和 RSS。区分重新拉起、旧助手残留与登录自动恢复。575 仍有低 CPU 助手残留，这项需单列。
- 重复十轮应用启动退出和前后台切换，在同亮度、同刷新率下对照 575，记录空闲 CPU、内存、线程、句柄、GPU 重连和日志。继续观察 30 分钟及一次休眠恢复。不得用单次采样宣布性能提升。

## 停止条件和交接

遇到启动循环、桌面持续黑屏、内核崩溃、数据异常、音量线程空转、重复服务重启、宿主测试失败、客体用例失败或超时，停止扩测并保存首次故障时间和最小复现。回退须恢复成套内核和 GPU 宿主，降级前先确认版本及数据兼容性。禁止直接删除用户数据。日志留本地，上传前去除账号、设备标识和路径中的私人信息。

## 文件系统专项测试

可先在 Android ARM64 API 33 及以上测试机运行独立原生测试。测试机需已授权 ADB，主机在解包目录核对 SHA256SUMS 后运行以下命令，替换 SERIAL。脚本只推送两个测试程序到新建临时目录，每项限时 180 秒，退出时清理该目录。失败时保留终端输出，暂缓扩测。

```sh
sh run-fs-device-check.sh SERIAL .
```

pathtest 检查路径、WebKit 链接和错误返回。workqtest 包含普通用户读写、文件截断、已打开描述符和只读父目录测试，也会运行原有线程测试。ADB shell 与应用沙箱的文件策略可能不同。新客体启动后，在非 root 桌面用户下运行以下命令。

```sh
python3 tests/guest/fs_semantics.py
```

按名称记录每个失败。旧环境可复现 7 个权限问题及普通硬链接失败。新版应拒绝 000 读取、对只写文件读写打开、在只读目录创建和重命名，并保留 umask 限制。普通硬链接必须另验 inode、写入可见性、链接计数和删除后存活。宿主拒绝原生链接时，此项可能仍失败，不能用 DNS 或固件别名测试替代。
