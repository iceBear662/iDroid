# 设备版 575 后续排查

## 证据与范围

交接目录的 `device-validation-575/SUMMARY.md` 记录了 OPD2409、Android 16 上的 575 验收。宿主测试通过，原六项客体回归共 60 次通过。120 秒观察期内 Siri 启动一次，桌面小组件可见。正常退出 ChatGPT 20 秒后仍有 5 个 Codex Aperitif、1 个渲染进程和 codex CLI。该记录不能证明具体阻塞位置。

在仍运行 575 的客体执行 `python3 tests/guest/runtime_regression.py --rounds 2`，16 次中 14 次通过。原有六项和新增父进程退出事件、套接字 EOF 测试两轮均通过。两次失败均来自新增的 `spawn_inheritance.py`。启用 CLOEXEC_DEFAULT 时，未指定保留的 fd 50 收到 EOF，1024、1820、2100 的对端仍然打开。显式继承和 dup2 对照组保持打开，符合预期。

当前 ChatGPT 进程树单次采样中可见的最高 fd 为 930，跨进程查询会过滤 2000 及以上的编号。还没有证据把上述泄漏与该应用残留直接关联。未主动退出当前会话。

## 源码调整

- `kernel/proc.cpp` 原先只处理 0 到 1023。现在按 32768 个槽记录保留动作，遍历 /proc/self/fd，枚举失败时扫描全范围。保留日志、内部通信、映像、GPU 和已有高位 CLOEXEC 清理路径。重点验证 SETEXEC、显式保留及多次重定向。
- 普通子进程超过一个时先用 WNOWAIT 观察整组。空闲时仍逐个核对托管子进程。发现退出或查询失败时恢复全扫描，保留 wait4 的状态归属。模拟 511 个普通子进程加 1 个托管子进程，空闲查询从 512 次降至 2 次。实际 CPU 收益待测。
- `kernel/ipc.cpp` 为注册端口和宿主特殊端口保存槽位与代次。读取、继承、替换、销毁时校验代次，避免访问复用槽中的新端口或误减引用。**IPC 共享布局改变，必须用配套组件完整冷启动，禁止热替换。** 回退同样需要冷启动。

## 候选版验证

本机六组源码夹具通过。可在仓库根目录依次运行下列命令，使用支持 C++20 的编译器。本机使用 Zig。第一组从源码抽取逻辑，以真实套接字、模拟目录、端口表和 waitid 验证分支。沙箱另有 101 项通过，固件准备工具顶层测试 7 项通过。

```sh
export CXX='zig c++'
for name in spawn_lifetime send_deadline runtime p1 macos_stats port_limit; do
  python3 tests/host/${name}_fixture.py || exit 1
done
zig c++ -std=c++20 -fno-exceptions -fno-rtti tests/host/sandboxtest.cpp -o /tmp/idroid-sandbox && /tmp/idroid-sandbox
(cd tools/fwprep && ./with-apfs.sh test -count=1 -run 'Test(ControlWidgetIntentDaemons|RefreshMacLaunchd|MacSettingsServicesStayOnDemand)' -v .)
```

Android arm64 的 ikernel 和 12 个测试程序完成交叉编译及链接。未运行候选版 Android 二进制，未生成 APK。交接目录 helper-exit/verification 下 baseline.log 与 spawn-before.log 属于 575，native.log 和 reaper.log 为本机夹具，后者增加了混合回收覆盖。

## 下一轮实机验收

1. 隔离实例运行 `scripts/test-host.sh`，核对 proclifecycle 的 pending 测试和 Mach 端口销毁、复用。使用匹配构建冷启动，验证登录、服务发现、应用启动和窗口恢复。
2. 先运行 `python3 tests/guest/spawn_inheritance.py`，预期前四项 True，末两项 False。再运行 `python3 tests/guest/runtime_regression.py --rounds 10`，目标 80 次通过。
3. 在独立于 ChatGPT 的客体终端执行 `python3 tests/guest/watch_helper_exit.py <主进程PID> --wait 120 --grace 20`，手动正常退出应用。脚本只观察，不清理进程。分别在 575 和候选版重复三轮，保留进程名、CPU 时间和 RSS。短命进程、PID 复用和观察前已脱离的后代可能影响结果。若仍残留，追踪各管道写端持有者和等待位置，区分进程主动驻留与 EOF 未到达。
4. 对照空闲、流式输出、重开和睡眠恢复时的 CPU 时间与内存，复核 Siri 重启次数、WidgetKit 刷新和控件操作。通过前保留 575 作为回退版本。
