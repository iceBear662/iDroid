# macOS 27.2.1 后台服务和资源统计复测

基线为 iceBear662/iDroid 的 experiment/upstream-59f5cea-electron，提交 39678034459d579abb74ce25ba17522be2f711e2。以下现场读数来自未替换内核的客户系统。没有上传设备标识、缓存内容或用户日志。

## 已复现的故障

- launchd 约每 10 秒重试一次 siriactionsd，退出码 1。独立启动诊断实例并启用标准错误日志后，WorkflowKit 报告已加载缓存的配置、进入沙箱后仍能访问配置缓存目录，随后退出。com.apple.bird 查找失败只是伴随现象。
- 单查 PID 1 返回 648 字节，全进程查询成功但长度为零。该版本的内核有空列表占位逻辑。
- host_statistics 的 CPU 接口只返回两个字，内容为 1、1。负载接口返回了 ARM64 类型码。逐核接口的计数仍会递增。
- 旧版 VM 统计全零，同一设备的 64 位 VM 统计已有四项非零页数。活动内存、缓存、交换和页错误等宿主统计只能近似对应 Darwin 指标。
- 临时文件的 Darwin F_PREALLOCATE 请求返回 EINVAL，Go 1.26.12 链接器在映射输出文件前失败。

## 修改范围

保留 mac-14、siriactionsd 和 VoiceShortcuts 的 Mach 服务注册。仅在 macOS 的 siriactionsd 显式应用配置后，限制其访问用户缓存下的 ShortcutsSandboxCache 目录和子项。访问控制同时作用于已有的文件路径检查和 sandbox_check，子进程继承。此项只覆盖该类缓存的路径访问，不实现完整的 Seatbelt，也没有验证现存文件描述符的处理。

进程枚举由 tiann/iDroid 的 dbfcdce18f516475aa375c70d72a0b229593bb43 移植，涉及 kernel/bsd_sysctl.cpp 和 kernel/proc.{h,cpp}。统计请求按 MIG 消息类型分派，汇总逐核计数，并转换旧版 VM 布局。远程任务的线程时间使用宿主进程累计值近似。F_PREALLOCATE 返回不支持，允许调用方按其自身逻辑回退到 ftruncate。

宿主可能禁止读取 /proc/vmstat、/proc/stat 或 cpuidle。缺失项目不应解释成实际零使用量。cpuidle 无法区分用户和内核时间。Linux 没有直接对应的 Mach factor。宿主总量不是单个虚拟环境的独占用量。未验证 top、活动监视器或数值精度。

## 本地测试

- Zig 0.14.1，C++20，以 aarch64-linux-gnu 编译 bsd、bsd_sysctl、mig、proc、sandbox 五个目标文件。不是 Android NDK 链接测试。
- 原生 sandboxtest 通过 101 项检查，其中 9 项覆盖缓存目录、子项、相似名称、目录外路径、路径规范化、进程选择和继承状态。
- 主机固定样本测试通过。两个 CPU 的累计值合计为 50、98、101、3，检查了短缓冲区、负载缩放、VM 页数、页错误和换页单位。
- Go 1.26.12 使用项目 with-apfs.sh 运行 7 个顶层测试通过。使用工作区内 Zig、zlib 和本地 Go 链接器兼容处理，未替换系统工具。只证明启动项注册和刷新逻辑仍通过测试。
- tests/guest/macos_host_stats.py 在未修改系统上按预期报告四项异常。新内核尚未在 Android 端运行。

## 完整测试的限制

未改动 tools/fwprep。用同一工具链运行 ./with-apfs.sh test -count=1 . 时有 8 个顶层测试失败，最后一项触发下标越界并终止，未完成全套测试。

- TestDeviceIdentityPreservesUnreadableFile、TestSparseBundleUnreadableBand、TestDisableDaemonsPreservesExistingOnFailure 对不可读文件或只读目录的预期不成立。
- TestDMGVolumes 的 HFS+ 和 APFS 镜像创建命令失败。
- TestInstallSubcache 的回读值不符，TestExtractWorkers 的硬链接检查失败。
- TestPrepareMacOSDataUmaskAndLaunchAgents 得到 0700，预期 0755。
- TestLegacyStoreMigrationRetry 未收到预期错误并发生 panic。需要在标准 macOS 环境中复核。

## 重测

在仓库根目录运行 python3 tests/host/macos_stats_fixture.py 检查数值转换。该脚本提取当前生产代码中的统计函数，使用固定样本编译运行，不覆盖真实 Mach IPC。沙箱测试可用 c++ -std=c++20 tests/host/sandboxtest.cpp -o sandboxtest 后运行 ./sandboxtest。


在 tools/fwprep 目录运行以下测试。

```sh
./with-apfs.sh test -count=1 -run 'Test(ControlWidgetIntentDaemons|RefreshMacLaunchd|MacSettingsServicesStayOnDemand)' -v .
```

在独立测试实例构建并部署匹配该分支的 Android 内核。保留旧版本用于回退。若先前应用过禁用 Siri 的补丁，先恢复原分支的启动配置并确认服务存在。不要同时应用旧的禁用补丁。

在 macOS 客户系统中运行以下命令。两次检查之间实际触发 WidgetKit 控件、快捷指令和 Finder 显示文件操作，同时确认配置缓存仍能在进入沙箱前加载。

```sh
python3 tests/guest/macos_host_stats.py
launchctl print "gui/$(id -u)/com.apple.siriactionsd" | grep -E 'runs =|state =|last exit'
sleep 120
launchctl print "gui/$(id -u)/com.apple.siriactionsd" | grep -E 'runs =|state =|last exit'
```

通过条件包括统计脚本正常退出，交互式控件实际执行，连续两分钟没有每十秒退出重启的模式。仅观察进程不再出现不足以确认修复。分别在空闲和负载下复测，并与同时间段的 Android 宿主数据比较。
