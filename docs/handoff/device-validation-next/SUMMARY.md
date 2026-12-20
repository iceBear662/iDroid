# codex/helper-exit / PadLab 576 实机验证摘要

时间：2026-12-20 13:56–（Asia/Shanghai）
设备：OPD2409 / Android 16 / SDK 36；macOS 客体 27.2.1（`26B131`）。
基线：设备原有 **PadLab 575**（`lab-codex-stable`），官方 `dev.idroid.panel` 1154 未动。

> **2026-12-20 15:15 修复候选 577**：已定位 576 ChatGPT 白屏/Helper signal 11
> 为首个坏提交 `fb1ecff8` 的 remote-window 冲突，并以
> `1279ba8a`（device-validation `e51c9a64`）修复；ChatGPT 恢复、
> host/runtime/FS-device 回归通过。详见 [FIX_577.md](FIX_577.md)。

## 结论

**候选 576 未通过本轮完整验收，不标 stable。** 同树构建、签名/版本预检、安装、
冷启动、host 套件、文件权限和 80 项次 runtime 回归都已通过；但 ChatGPT 退出后
Helper 仍残留，并且本轮日志出现 33 次同一地址的 Codex (Aperitif) guest signal 11。
两个问题都按停止条件保留原样，没有用杀进程或放宽断言掩盖。

## 后续（14:46–14:49）：ChatGPT 白屏，已回退 575

用户反馈 ChatGPT 打不开后，在 576 上重新测量：

- `lsappinfo` 一开始没有 ChatGPT 主进程，只见 PPID=1 的 Helper 残留。
- 14:47 执行 `open -a ChatGPT` 后，主进程 **434** 持续存在且为 front；
  12 秒和约 40 秒后的截图都仍是白底 OpenAI 加载动画，未见主界面。
- 为恢复使用，**回退安装 575**（`adb install -r -d`）并冷启动登录；数据
  inode `1280068`、firstInstallTime、官方 1154 仍保持。14:49 在 575 上
  `open -a ChatGPT`：2–3 秒出现主进程 **269**，15 秒内已显示原登录会话
  的主界面；575 当前 `ikernel.log` 的 `guest fault` 与 `signal 11` 都为 0。

因此 **ChatGPT 白屏是 576 相对 575 的行为回归**（同一数据、同一登录），
不是数据损坏；具体内核提交尚未二分。当前设备已回到 575 供用户使用。
对照文字记录见 `logs/chatgpt-rollback-comparison.md`。

## 已完成的验证

- 源码：`codex/helper-exit` `1a2af2e08b6e991bcd9427df22d9661884cb8994`，
  tree `ebd1a7a352840f534580cc43423c75b86f5e0a1f`；远端与本地一致。
- 同树重建：kernel、fwprep、camera/audio/gamepad/installer/dns/location、
  GPU lib/bundle/host/shim 与 Android Shell。
- 候选：versionCode **576**，versionName `lab-codex-helper-exit`，
  SHA-256 `ab6c16cb798886348591c3c4d0a72c30623b03b96f6679347c1fb7e6a7481a27`。
- APK 预检：575 → 576，包名、签名（CN=PadLab Local Development）与版本检查通过。
- 安装：`adb install -r` 成功；数据 inode `1280068`、`firstInstallTime=2026-12-13 20:21:08`
  保持；官方 1154 未动。冷启动后实际运行的 ikernel hash 与构建产物和 APK 内文件一致：
  `511dedc7bf26fef1364384df402b21de5ac39c8e92ae8523650eb66ffef3cdfc`
  （575 为 `90177ab5…`，确认不是旧内核）。
- **host 全套** `scripts/test-host.sh`：退出码 0（64 秒）。首次失败是旧测试期望
  未跟上新的 MIG 容量语义；按新语义修正测试后全套通过（见 `REGRESSION.md`）。
- **`pathtest` / `workqtest`**：用 `FS-device` 原生包（SOURCE tree 同一 `ebd1a7a3`、
  SHA256SUMS 全部校验）在设备成功运行，`Both native tests passed`。
- **`fs_semantics.py`**：000 读取、只写、只读目录、umask 等通过；唯一失败是
  已知的 `link EACCES(13)`（Android 宿主普通硬链接限制）。
- **`runtime_regression.py`**：1 轮 8/8 通过，随后 **10 轮 80/80 通过**，
  `Failures: []`、`RC=0`。高号 fd 继承（`spawn_inheritance`）通过。
  首轮失败经诊断是测试单次 `select()` 的竞态，不是高号 fd 仍泄漏；
  已用同一个 0.3 秒总时限等待所有 pending fd 后稳定通过。
- Siri：120 秒前后均为 `state=not running, runs=0`，没有重启循环
  （与 575 的 running 状态不同，原因未定）。
- WidgetKit：桌面时钟、日历、天气显示；`com.apple.chronod` 为
  `state=running, runs=1`。
- GPU：Safari 打开 apple.com，显示正常，触摸滚动到 AirPods 区块；
  `gpu-host.log` 中 device lost / no room / fatal 为 0。
- 文件 I/O 冒烟：16 MiB 写入+fsync、复制校验、zip 64 文件解压、
  SQLite 5000 行读写+`integrity_check=ok`、500 文件创建与 5000 次 stat 全部通过。
- **ChatGPT Helper（阻塞）**：`watch_helper_exit.py 646` 观察正常退出，
  主进程消失后 20 秒宽限期仍存 **4 个旧 Helper**（656/657/659/664，PPID=1）；
  Activity Monitor 还看到前一次会话留下的 Helper，累计 9 个孤儿。
- **Helper signal 11（阻塞）**：当前 `ikernel.log` 中 33 次
  `Codex (Aperitif)` `signal 11 code 2 pc 0x1858de3e4 fault 0x410000030`。
  后续用 575 做对照后（见上），ChatGPT 白屏已确认是 576 回归。

测试收集完证据后，于 14:35:50–14:35:54 对上述 9 个旧 Helper 发送 TERM，全部退出
（`logs/helper-cleanup.log`）。这是收尾清理，不表示问题已修复。

## 测试代码修正（不改内核）

`codex/device-validation` 在 `1a2af2e0` 之上仅有两个**测试**提交：

- `d5a11172`：`threadinfotest` 按 `KERN_PROGRESS` P0-3a 的容量语义，断言
  小于 36 字节返回 0、36–63 字节返回 36 字节 `KERN_RESOURCE_SHORTAGE`（ret=6）、
  ≥64 字节才返回 64 字节。
- `39d41d2f`：`spawn_inheritance` 在同一 0.3 秒总时限内等待全部未就绪 fd，
  避免只等到 fd 50 就提前采样。

原始失败日志保留在 `logs/host-tests-initial.log`、
`logs/runtime-regression-1-before-testfix.log` 与诊断日志中。

## 未完成 / 停止扩测

- 未做 2 小时长稳；按用户指示只做了 5 分钟轻量观测（14:29:34–14:34:35，
  11 个采样点，结果见 `PERFORMANCE.md`）；无 sleep/wake、内存压力、10 次应用启停。
- ChatGPT 未登录，无法做真实长对话/流式回复；WidgetKit 控件交互未做；
  "应用安装"未做。
- 未做同条件 575 的 A/B CPU/内存/温升对比，也未保存 575 的 `ikernel.log`。
- 没有修改任何内核逻辑；两处测试修正单独记在两个测试 commit。

## 材料

- [BUILD_INFO.md](BUILD_INFO.md)：源码、构建、预检、安装与回退信息。
- [REGRESSION.md](REGRESSION.md)：host / guest 回归、逐项结果与复现命令。
- [PERFORMANCE.md](PERFORMANCE.md)：观测到的 CPU、RSS、进程数、I/O、5 分钟采样。
- [KNOWN_ISSUES.md](KNOWN_ISSUES.md)：每个问题的复现、证据、根因线索与建议。
- [logs/](logs/)：原始日志（已去主机路径/设备序列等）与关键摘录。
