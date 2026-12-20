# KNOWN_ISSUES — codex/helper-exit 576 实机验证

> **577 修复更新（15:15）**：第 2/4 节的 ChatGPT 白屏与 Helper signal 11
> 已由 remote-window 避开补丁修复（`1279ba8a` / `e51c9a64`），见
> [FIX_577.md](FIX_577.md)。第 1 节的 Helper 退出残留未在 577 重测；
> 其余旧问题不能因 577 修复而视为关闭。

每一项都区分：已确认的产品问题、测试代码问题、未知是否回归。
本次没有修改内核逻辑，也没有删除断言或杀进程来把失败“做绿”。

## 1. [阻塞·旧问题未修] ChatGPT 正常退出后 Helper 仍残留

### 复现

1. 在已登录的 macOS 客体中用普通用户打开 ChatGPT：
   `open -a ChatGPT`，等主界面出现。
2. 从 Activity Monitor / ps 得到主进程 PID（本轮为 646）。
3. 在另一终端先启动观察器，再正常退出：
   `python3 tests/guest/watch_helper_exit.py 646 --wait 60 --grace 20`
   `osascript -e 'tell application "ChatGPT" to quit'`
4. 读观察器输出。

### 期望

主进程退出后所有其后代也退出；20 秒宽限期后没有残留。

### 实际

- 主进程 646 消失，watcher 打印 `parent no longer listed`。
- 20 秒后仍打印 `still listed after grace: [656, 657, 659, 664]`：
  3 × `Codex (Aperitif)`（656/657/659）+ 1 × `Codex (Aperitif Renderer)`（664），
  PPID 都变成 1。
- 用户先前一次退出重开留下的 464/466/479/486/640 也还在；随后 Activity
  Monitor `codex` 过滤累计看到 9 个孤儿进程（CPU 0.0–0.4%）。
- 退出后 4 个残留共约 1.27 GiB RSS。

### 证据

- `logs/helper-exit-watch-646.log`（14:26:16–14:26:41）
- 本轮工作目录截图 `576-activity-after-helper-exit.png`
- 575 上一轮也观察到退出后残留 5 Aperitif + 1 Renderer + 1 codex CLI。

### 涉及模块与初步分析

- 直接入口是 Codex Aperitif 的退出/清理行为；内核侧涉及
  `kernel/proc.cpp`（进程退出、reap、fd 传家）、`kernel/ipc.cpp`（Mach 端口死亡）、
  `kernel/kevent.cpp`（EVFILT_PROC/NOTE_EXIT）及 `kernel/threads.cpp`。
- 现有证据只证明“退出主进程后子进程未退出且 PPID=1”，没有证明
  是哪一个内核路径遗漏。上一轮 575 已有同样现象。
- 建议先读 Codex Helper 自身日志；然后检查它的 shutdown 是否依赖已断开的
  Mach/pipe/NSXPC 连接、父进程死亡通知是否到达，再决定修 应用/Helper
  还是内核的端口死亡事件。不要通过外部 `kill` 掩盖。

### 回归判定

**不是 576 新引入的回归；575 已存在，576 未修复。**

收集完 watcher 与截图证据后，本轮于 2026-12-20 14:35:50–14:35:54 对残留的
9 个 Helper 发送 TERM，全部退出（见 `logs/helper-cleanup.log`）。
这是清理现场，不是修复结论。

## 2. [阻塞·575 对照确认] Codex (Aperitif) 反复 guest signal 11，ChatGPT 白屏

### 复现

576 上冷启动登录后，用 `open -a ChatGPT` 打开 ChatGPT（本轮未登录），
观察 `ikernel.log` 的 `guest fault` 与 `guest process ends on signal 11`。
Activity Monitor 期间活动进程中有多个 Codex (Aperitif)。

### 期望

Helper 正常启动；不应有 guest signal 11。

### 实际

当前 `ikernel.log` 有 **33** 条同一路径的 guest fault：

```text
Codex (Aperitif) ... signal 11 code 2
pc 0x1858de3e4 lr 0x1858de088 fault 0x410000030
```

例子：pid 485、495、499、505、510、516、522、528、546、552、569、591、
596、601、607、611、620、625、635、663、675、681、685、689、695、710、
714、744（及若干同 PC 进程），每次随后打印
`ikernel: guest process ends on signal 11`。
同一条日志里还有多次 `CodexCLI codex ... host signal 15`。

### 证据

- `logs/helper-signal11.log`（33 条 fault 摘要 + 一组完整寄存器/栈帧）
- 完整约 666 KB 的 `files/mac/ikernel.log` 留在本地忽略目录，未上传。
- `guest` fault 地址 `0x410000030` 位于 iDroid 的远端映射窗口
  `[0x410000000, 0x4f0000000)`。

### 涉及模块与初步分析

- `kernel/vm.cpp` / `kernel/memobj.cpp` 的远端映射、继承和回收路径；
  `kernel/signals.cpp` 的 guest fault 上报；也可能是 Helper 本身撞入未映射地址。
- 576 相对 575 新增了 `1d3996d5` 远程地址区间、`fb1ecff8` 远端映射/备份文件保护、
  `73795623` fork 继承 VM 页、`349e3c5f` 全面审计等。需要把
  `0x1858de3e4` 符号化到具体模块并看 `0x410000030` 附近是否应有映射。
- 14:46 用户报告 ChatGPT 打不开；576 上 `open -a ChatGPT` 能启动主进程 434，
  但到 14:47:46 的约 40 秒里都停在白底 OpenAI 加载页，主进程并未立刻退出。
- 随后同签名回退 575（数据 inode/firstInstallTime 未变），登录后 14:49
  `open -a ChatGPT`：2–3 秒出现主进程 269，15 秒内显示原登录会话的主界面。
  575 当前 `ikernel.log` 中 `guest fault` 0 条、`signal 11` 0 条。
- 因而 **576 的 ChatGPT 不可用是与 575 的直接对照回归**；精确到哪个提交
  尚未二分，最值得先查上面列出的远端 VM / IOKit / IPC 批次。

### 回归判定

**ChatGPT 白屏已在 575/576 同数据对照中确认为 576 回归。** 同一 signal 11
在 575 的短时启动日志中为 0 条；精确引入提交尚未二分，需继续追。

## 3. [已知·旧限制] `fs_semantics` 普通硬链接 EACCES

### 复现

```sh
python3 tests/guest/fs_semantics.py
```

### 实际

`link 13 expected 0`，`Failures: ['link']`，RC=1。
文件权限、只写/只读目录、umask 等检查已通过。

### 证据 / 分析

- `logs/fs-semantics.log`。
- 这是任务中已知的“Android 宿主对普通硬链接的限制”；575 也失败。
- 未用 DNS 或固件别名假充硬链接测试。
- 建议先确认 Android 数据分区/SELinux 的普通 `linkat` 限制，再决定是否
  以应用层别名等兼容方式处理；这属于旧问题，不是 576 新增。

## 4. [已确认·576 回归] ChatGPT 白屏 / 启动不可用

- 576 上从 `open -a ChatGPT` 到主界面不可用：主进程 434 在 40 秒时仍白底
  OpenAI 加载动画；更早的几次会话还会主进程重建、退回白屏。
- 575 同数据回退后的对照：`open -a ChatGPT` 后 2–3 秒出现主进程 269，
  15 秒内呈现原已登录会话的主界面。
- 处理：已回退 575 供用户使用；576 保留在本地工作目录，待内核修正后
  可重新安装。具体引入 commit 未二分，见第 2 节的 VM/IPC/IOKit 线索。

## 5. [观察] Siri 服务 120 秒内未运行

- 两次 `launchctl print gui/$(id -u)/com.apple.siriactionsd` 都是
  `state=not running, runs=0, last exit=(never exited)`；没有每 10 秒重启。
- 575 上一轮曾读到 `state=running, runs=1`；可能只是按需启动或前置会话不同。
- 本机没有真正调用 Siri，所以最多能说“没有重启循环”，不能据此说 Siri 功能已验证。

## 6. [观察] guest `ps` 的 %CPU / RSS 列为 0

`ps -axo pid,ppid,%cpu,rss,command` 给所有进程 `%cpu=0.0, rss=0`，
与 Activity Monitor 不符；`watch_helper_exit.py` 的 `proc_pidinfo` 能取得真实
CPU ticks/RSS。这是 ps 输出限制，未判定为新回归；性能数据只使用后两者。

## 7. 已解决 / 测试代码问题（不是产品回归）

- **P0-3a MIG 容量测试过时**：`threadinfotest` 旧断言仍期望 64 字节；
  `349e3c5f` 语义为 <36 返回 0、36–63 返回 36 字节
  `KERN_RESOURCE_SHORTAGE`、≥64 返回 64 字节。已在
  `d5a11172` 按新语义补全三档断言；内核未改。
- **`spawn_inheritance` 单次 select 竞态**：低号 fd 50 先 EOF 后 select
  立即返回，未等到 1024/1820/2100；临时日志显示关闭已成功，子进程的
  `/dev/fd` 扫描也没有这几个 fd。已在 `39d41d2f` 用同一个 0.3 秒总
  时限等待全部 pending fd；10 轮通过。内核未改。
- **`workqtest` 不在 test-host.sh HOST_TESTS**：按 PADLAB 另行用
  FS-device 原生入口成功运行；见 REGRESSION。

## 8. 尚未测试的风险

2 小时长稳、睡眠/唤醒、锁屏后的恢复、内存压力、GPU 帧时间、
WidgetKit 控件执行、ChatGPT 登录后的流式回复、应用安装、
大文件/冷磁盘 I/O 性能对照、575 的同条件 A/B 与发热。
