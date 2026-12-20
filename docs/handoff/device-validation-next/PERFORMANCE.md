# PERFORMANCE — codex/helper-exit 576

## 说明

本轮没有做受控的 575 A/B 基准，也没有完整的 2 小时长稳。下面区分
**直接测量** 与 **历史 575 参考值**；温度和 5 分钟观测结果单列。
所有 Activity Monitor 数值来自截图，`watch_helper_exit.py` 数值是同一
`proc_pidinfo` 接口。

## 1. ChatGPT / Helper 直接观测（576）

### 启动期 Activity Monitor（14:23:45）

启动 ChatGPT 后、主 UI 初次出现时：

- 用户 CPU **61.04%**，系统 0%，空闲 38.96%；进程 221、线程 1,768。
- ChatGPT 17.7% CPU、34.48 s CPU time、77 线程；
  Codex (Aperitif) 13.1% / 8.7% 两个进程；
  WindowServer 42.7%；Activity Monitor 4.6%。
- `gpu-host.log` 中 device lost/no room/fatal 为 0。

这组数字是启动/加载的瞬时负载，不能当作空闲值。

### 正常退出前后 `watch_helper_exit.py 646`（14:26:16–14:26:41）

ChatGPT 主进程 646：RSS 585 MiB，CPU ticks 821,760,000（Activity Monitor
在同期显示 34.48 s，按 24 MHz 换算约 34.24 s，相互一致），9 sockets、16 pipes。
启动后观察到的后代：

| PID | 角色 | RSS MiB | CPU ticks |
|---|---|---:|---:|
| 656 | Codex (Aperitif) | 353 | 325,920,000 |
| 657 | Codex (Aperitif) | 330 | 10,560,000 |
| 659 | Codex (Aperitif) | 322 | 3,600,000 |
| 661 | bare-modifier-monitor | 116 | 3,600,000 |
| 664 | Codex (Aperitif Renderer) | 334 | 3,840,000 |
| 748 | Codex (Aperitif Renderer) | 371 | 112,560,000 |

`osascript quit` 后主进程消失。等待 20 秒宽限期，仍有：

| PID | 角色 | PPID | RSS MiB | CPU ticks | 20 秒内变化 |
|---|---|---|---:|---:|---|
| 656 | Codex (Aperitif) | 1 | 336 | 332,160,000 | 很小 |
| 657 | Codex (Aperitif) | 1 | 313 | 10,800,000 | +240,000 |
| 659 | Codex (Aperitif) | 1 | 304 | 3,840,000 | +240,000 |
| 664 | Codex (Aperitif Renderer) | 1 | 316 | 3,840,000 | 0 |

即约 1.27 GiB RSS 的 4 个进程留在后台，CPU 很低（多数 0%）。
该现象不是 576 新出现：575 最后一轮 ChatGPT 退出后也留下 5 个
Aperitif + 1 个 Renderer + 1 个 codex CLI（见上一轮
`work/codex-stable-2026-12-19/runtime-regression.txt` 与报告）。

### 退出后 Activity Monitor（14:28:30）

用户先手动退出重开一次 ChatGPT，再由我们用 watcher 正常退出第二次。
此时 `codex` 过滤显示 **9 个 Codex 孤儿进程**：
464、640、466、657、479、656、664、486、659；
CPU 列 0.0–0.4%，进程 254、线程 1,964、用户 CPU 44.91%、空闲 55.09%。
（其中 464/466/479/486/640 是第一次会话残留，656/657/659/664 是第二次。）
截图见本轮工作目录 `576-activity-after-helper-exit.png`。

### 575 参考（非本轮同条件）

- 上一轮 575：ChatGPT 在后台时 Activity Monitor 看到 8 个 Aperitif + 1 个
  codex，相关进程 0.2–0.6% CPU；总进程 253–256，用户 CPU 40–64%。
- 正常退出后仍有 5 Aperitif + 1 Renderer + 1 codex CLI。
- 因此本轮 576 同样没有修好退出回收；由于条件、会话数和应用有差异，
  不能据此量化“改善”或“回退”。

## 2. 文件 I/O 冒烟（576，TMPDIR 内）

用 `tests/file_io_check.py` 在普通用户下顺序执行：

| 操作 | 时间 | 结果 |
|---|---:|---|
| 16 MiB 写入 + fsync + close | 0.0117 s | 通过 |
| 读取并 SHA-256 校验 16 MiB | 0.0144 s | 匹配 |
| 复制 16 MiB | 0.0089 s | 通过 |
| 复制内容比较 | 0.0123 s | same=True |
| 生成 zip（64 文件） | 0.0076 s | 11,388 bytes |
| 解压 + 文件数校验 | 0.0136 s + 0.0042 s | 64 文件 |
| SQLite WAL 写 5000 行 | 0.0099 s | 通过 |
| 重新打开读取 + integrity_check | 0.0009 s | 5000 行 / ok |
| 创建 500 个文件 | 0.0197 s | 通过 |
| 5000 次 stat | 0.0804 s | n=5000 |

这是缓存/小数据的冒烟测试，没有与 575 做对照，不能据此排除权限检查在新
大量小文件/冷盘场景的回退；没有测长时间大文件、磁盘同步后的刷盘延迟或
应用安装。

## 3. 其他统计

- Siri：120 秒两次都 `not running / runs=0`，无重启循环；不是活跃使用验证。
- `chronod`：`state = running, runs = 1, last exit = (never exited)`。
- `macos_host_stats.py` 通过；`vm_stat` 和 5 分钟 soak 的 vm_stat 另见日志。
- `ps -axo pid,ppid,%cpu,rss,command` 在 guest 中对所有进程都显示
  `%cpu=0.0, rss=0`，不能拿来算统计；Activity Monitor 与
  `proc_pidinfo`（watch_helper_exit）才有真实 CPU/RSS。这是 `ps` 的
  输出限制，未认定为 576 新回归。

## 4. 5 分钟轻量连续观测

用户于 14:33 指示“5 分钟就够了，30 分钟太长”，因此原计划的
30 分钟观测在 14:34:48 停止。实际区间 2026-12-20 14:29:34–14:34:35，
每 30 秒一次，共 **11 个采样点**（`logs/soak-5min.log`）：

- 进程数 11 次都是 **258**；`ps -axo command=` 中
  `Codex (Aperitif)` 数 11 次都是 **7**（不含 Renderer）。
- `vm_stat` 页数：free 14,266–40,097、active 99,888–147,598、
  inactive 89,746–128,016、wired 135,624–135,729；
  `Pages occupied by compressor`、`Pageouts`、`Swapouts` 均为 0。
- Android 侧 6 个点（14:29:38–14:34:38）：电池 100%，
  温度 28.3–28.4°C，`Thermal Status: 0`。
- 14:34:48 检查 `soak_30.sh` 进程数为 0（`logs/soak-processes-after-kill.txt`）。

这只覆盖了约 5 分钟的空闲状态，不能替代长稳；没有执行 2 小时连续运行，
也没有 sleep/wake、内存压力或后台长对话测试。

## 5. 未完成的性能对照

- 无 575 同条件 A/B（同亮度、同刷新率、同会话/台账）。
- 无全程 CPU 采样、无 GPU 帧时间统计、无功耗测量，未把 `dumpsys battery`
  温度当作 Wi-Fi/负载温升结论。
- 未做应用安装和后门启动延迟对比。
