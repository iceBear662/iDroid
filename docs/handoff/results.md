# 验证结果与复测步骤

[交接首页](../../AGENT_HANDOFF.md) · [稳定性报告](stability.md)

| 环境 | 结果 | 证据与范围 |
|---|---|---|
| 原设备旧内核 | 六项均失败 | [旧设备输出](guest-baseline.md)。其中一次空队列在 300 ms 内唤醒 183143 次。未确认运行中的版本号，不能作为本分支实测。 |
| 本机源码隔离 | 五组检查通过 | [本地输出](local-results.md)。包括模拟 IPC 调度、6000 次 CPU 采样、40000 次并发峰值更新、压力恢复及参数处理。使用了宿主替身。 |
| 本机其他回归 | 101 项沙箱检查、7 个顶层 Go 专项测试通过 | [本地输出](local-results.md)。另有 10000 轮用管道模拟通知的活动列表检查，未覆盖真实 Linux eventfd 并发。 |
| Android ARM64 交叉构建 | 51 个内核编译单元，11 个测试程序已链接 | [构建输出](build-results.md)。Zig Clang 与 LLD、Android NDK r29、API 33。未打包或部署。 |
| 新内核设备验收 | 待执行 | 暂无实际 CPU 降幅、功耗、长稳、Siri 重试或 WidgetKit 控件可用性结论。 |

## 本机复测

在仓库根目录执行。需要 Python 3、支持 C++20 的编译器。示例用 Zig，可按环境替换 CXX。源码隔离测试会按文件中的函数和注释提取代码，重构后需先检查提取范围。

```sh
set -e
export CXX="zig c++"
for test in send_deadline_fixture runtime_fixture p1_fixture macos_stats_fixture port_limit_fixture
do
  python3 "tests/host/$test.py"
done
tmpdir=$(mktemp -d)
zig c++ -std=c++20 -fno-exceptions -fno-rtti tests/host/sandboxtest.cpp -o "$tmpdir/sandboxtest"
"$tmpdir/sandboxtest"
(cd tools/fwprep && ./with-apfs.sh test -count=1 -run 'Test(ControlWidgetIntentDaemons|RefreshMacLaunchd|MacSettingsServicesStayOnDemand)' -v .)
```

Go 专项需要项目的 Go 和 APFS 构建环境。早期完整 fwprep 套件在本机有以下八项失败后中断，未确认候选版全部消除。环境限制见[早期记录](../macos-widgetkit-stats.md)。仅保留失败测试名，未公开本机原始环境日志。

- `TestDeviceIdentityPreservesUnreadableFile`
- `TestSparseBundleUnreadableBand`
- `TestDMGVolumes`
- `TestInstallSubcache`
- `TestExtractWorkers`
- `TestDisableDaemonsPreservesExistingOnFailure`
- `TestPrepareMacOSDataUmaskAndLaunchAgents`
- `TestLegacyStoreMigrationRetry`

## 设备复测

先在隔离 Android 实例运行[构建清单](build-results.md)中的程序。重点核对 msgtest 的满队列超时、销毁和中断，keventactivetest 的压力恢复及取消订阅，socktest 的回环网络行为。可对照[项目测试脚本](../../scripts/test-host.sh)。

完整启动匹配版本的 macOS 客体，在仓库根目录运行。脚本只依赖同目录中的六项测试和 Python 3，单项超时 30 秒，任一失败时最终退出码为非零。

```sh
python3 tests/guest/runtime_regression.py --rounds 10
```

首次运行可用单轮定位问题。每次记录源码提交、镜像版本、硬件、运行轮数、失败项、退出码和最小复现。成功后仍需执行[交接首页](../../AGENT_HANDOFF.md)的应用级验证。新结果请另建记录，保留旧基线。
