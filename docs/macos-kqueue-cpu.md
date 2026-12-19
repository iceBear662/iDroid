# ChatGPT 与 Electron 空唤醒排查

## 现场证据

在 macOS 27.2.1 客户系统上按 proc_pidinfo 的 PROC_PIDTASKINFO 两次累计时间差采样。该分支以 24 MHz 计时，单核满载为 100%。三轮 4、8、15 秒采样中，ChatGPT 主进程约 85% 至 87%，四个 Codex (Aperitif) 进程各约 74% 至 78%，以系统时间为主。两项属于上次已退出会话，另外两项属于当前会话。旧进程收到 SIGTERM 后有一个退出，另一个仍在。随后主进程和当前会话的两个辅助进程仍然很忙。没有将它们强制结束。

在旧内核上用独立管道写入一次，取完 kevent 并读空管道后，队列已无事件，poll 仍一直返回 POLLIN。两次测试在 300 ms 内分别得到 176132 和 157901 次空唤醒。这是测试循环次数，不能直接当成 ChatGPT 自身的唤醒次数。

[Electron 的 macOS PollEvents](https://github.com/electron/electron/blob/main/shell/common/node_bindings_mac.cc) 等待 libuv 后端 fd 的 POLLIN。iDroid 中 signal_kq 原先对每次激活都写 eventfd，事件耗尽时没有对应的读取。系统调用路径能够解释负载特征。尚未取得 ChatGPT 自身的线程级跟踪或新旧内核对照数据，无法证明负载全部来自这一处。

## 修改

在队列锁保护下，让可轮询队列的 eventfd 对应活跃列表的空与非空状态。第一个事件入队时写一个通知，最后一个事件移除时读走通知，部分提取时保持可读。单个持续活跃事件无需摘下再挂回。原有 futex 等待者仍按激活唤醒。禁止通过 F_SETFL 和 FIONBIO 清除队列底层 fd 的非阻塞模式，避免持锁阻塞。没有在事件循环里增加固定延时，也没有按应用名称限速。

## 验证边界

- 本机测试提取修改后的 active_list_add 和 active_list_remove，以非阻塞管道模拟通知，检查重复激活、分批取走、dup 以及无 fd 的队列。10000 轮每轮 31 个事件，10000 次写、10000 次清空，未观察到误报或漏报。模拟未覆盖实际 Linux eventfd、并发销毁与完整 IPC。
- Zig 0.14.1 的 Clang/LLD 加 Android NDK r29 的头文件、静态库和启动对象，目标 aarch64-linux-android33。已链接完整 ikernel 和 keventactivetest，检查 ARM64、静态 ELF、入口点和 16 KiB 对齐。使用了自建编译命令，未经过官方打包、签名和 Android 运行验证。
- 交付的内核含前一轮 b65be9d 的其他修改。要隔离性能差异，建议以同一编译配置比较 b65be9d 和本提交。单独应用性能补丁前先检查基线是否一致。

## 真机验收

先在独立 Android 测试实例运行 keventactivetest，确认活动列表、定时器、分批提取、关闭与 fork 检查均通过。再用项目标准构建流程部署到测试实例。不要用未验证的可执行文件直接覆盖主实例或卸载现有应用。

在测试实例的 macOS 内运行 python3 tests/guest/kqueue_poll_idle.py，预期 300 ms 内无空唤醒且 100 次重新激活成功。再在应用启动、空闲两分钟、流式回复、停止生成和退出重开这几种情况下重复采样。核对输入响应、窗口刷新、网络、子进程退出和 CPU 差异。若仍有大量系统时间，下一步需要在 Android 端按线程分析实际的 poll、kevent、futex 与 IPC 唤醒。
