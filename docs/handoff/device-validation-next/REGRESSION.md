# REGRESSION — codex/helper-exit 576

所有测试在 OPD2409 / Android 16 的 PadLab 576 上运行；
macOS 客体是原 575 的 27.2.1（26B131）数据。

> **修复候选 577 的复测**（15:09–15:15；不同安装、相同用户数据）：
> `scripts/test-host.sh` rc=0（含新 remote-window host 断言）；
> `runtime_regression.py --rounds 1` 8/8、`--rounds 10` 80/80，均 Failures: []；
> `FS-device` 的 `workqtest` + `pathtest` rc=0（SHA256SUMS 全 OK）；
> `fs_semantics.py` 仍只有已知 `link` EACCES(13) 一项失败。
> 详见 [FIX_577.md](FIX_577.md) 和 `logs/fix577-*`。

## 1. Android host 测试

### 1.1 首轮：旧测试期望与新 MIG 语义冲突

命令：`scripts/test-host.sh`（ANDROID_SERIAL 指向设备，NDK 29，
platform 37，build-tools 36.0.0）。

- 退出码 **1**，56 秒。
- 首个失败：`threadinfotest` 第一条 `check_method_replies`（cap=0）：
  实际 `sizes=0,0`，期望仍是 64。接着 `FAILED`。

诊断（临时构建，不改内核逻辑）：

- cap 0–35：返回 size=0；
- cap 36–63：返回 size=36，ret=6 `KERN_RESOURCE_SHORTAGE`；
- cap ≥64：返回原 64 字节。

这是 `KERN_PROGRESS` 的 P0-3a 新容量语义（commit `349e3c5f`），
旧 `threadinfotest` 未随之更新。不是 576 运行失败或内存越界。

处理：`d5a11172` 把 `tests/host/threadinfotest.cpp` 的断言改为检查
上述三个区间（保持/增强断言）；未改内核。完整原始失败 / 诊断日志：
`logs/host-tests-initial.log`、`logs/threadinfotest-standalone.log`、
`logs/threadinfotest-diag.log`、`logs/threadinfotest-diag-caps.log`。

### 1.2 修正测试后的完整套件

命令：`scripts/test-host.sh`；退出码 **0**，64 秒。

全量套件（`scripts/test-host.sh` 的 `HOST_TESTS` + `locktest`）通过，
包含：`pathtest`、`locktest`、`msgtest`、`memobjtest`、`fileporttest`、
`socktest`、`iokittest`、`iosurfacetest`、`audiolinktest` 等。
代表性输出：`msgtest: all ok`、`memobjtest: 257 passed, 0 failed`、
`iosurfacetest: all ok`、`fileporttest: ok`、`socktest: all ok`、
`keventactivetest: all ok`、`sandboxtest: all ok`。
日志：`logs/host-tests-after-testfix.log`。

### 1.3 `workqtest` 与 `pathtest`（单独原生入口）

`scripts/test-host.sh` 的 `HOST_TESTS` **没有**列入 `workqtest`
（只存在于 `IDROID_TARGET=local` 编译路径）；所以另外使用交接包里的
`FS-device`：

- `FS-device/SOURCE` 第二行为 `ebd1a7a352840f534580cc43423c75b86f5e0a1f`，
  与当前 tree 相同；`shasum -a 256 -c SHA256SUMS` 全 OK。
- 在设备目录执行 `sh run-fs-device-check.sh <serial> .`：
  - `pathtest: all ok`
  - `workqtest` 完成，输出包含新的实际文件权限场景；
  - 最终 `Both native tests passed`，退出码 **0**。
- 日志：`logs/fs-device-check.log`。

备注：日志中有多行 `ikernel: workqueue: thread failed`，是 workqtest 的
线程创建失败注入用例的预期日志，最终结果为通过。

## 2. macOS guest 文件语义

在登录后的普通桌面用户下、于 `tests/guest` 运行 `python3 fs_semantics.py`：

| 检查 | 结果 |
|---|---|
| chmod 000 后读取 | EACCES(13)，通过 |
| 只写文件 O_WRONLY / O_RDWR | 0 / EACCES(13)，通过 |
| 只读文件 O_TRUNC | EACCES(13)，通过 |
| 只读目录已有文件 O_CREAT 打开 | 0，通过 |
| 只读目录 create / mkdir / rename | EACCES(13)，均通过 |
| 文件/目录 umask（077） | 无失败条目，通过 |
| 普通硬链接 | EACCES(13)，期望 0，**失败** |

`Failures: ['link']`，RC=1。硬链接属于任务列出的已知
“Android 宿主普通硬链接限制”，不是 576 新回归；未用 DNS 或固件别名替代。
日志：`logs/fs-semantics.log`。

## 3. runtime_regression（8 项 × 1 轮 / 10 轮）

### 3.1 首次 1 轮失败与定位

先运行 `runtime_regression.py --rounds 1`：7 项通过，
`spawn_inheritance` 失败，输出
`EOF for low, 1024, 1820, 2100, inherit, dup2: [True, False, False, False, False, False]`。

诊断（临时 577/578 诊断包，仅给 `close_unlisted` 加日志）：

- `F_GETFD` 实测这些 fd 都是 0，inheritable=True；
- `close_unlisted` 对 1024/1820/2100 实际执行单次 drop，drop 后
  `fcntl(F_GETFD)` 返回 -1（errno 9）；
- 子进程 exec 后 `os.fstat` 扫描 0–4095，看到 0、1000、1200、1450、
  2000–2016、2048，没有 1024/1820/2100；
- 同一包的重复运行结果会从 `[T,F,F,F,F,F]` 变到 `[T,T,F,F,F,F]`，
  修改打印后偶然全 True。

根因：测试只调用一次 `select(peers, ..., 0.3)`；fd 50 最早收到 EOF，
select 立即返回，后续 1024/1820/2100 还没来得及被采样。不是高号 fd
继续继承。**高号 fd 的修复工作正常**。

处理：`39d41d2f` 把 `tests/guest/spawn_inheritance.py` 改为在同一
0.3 秒总 deadline 内，对尚未就绪的 fd 继续 select（断言不变）；未改内核。
原失败日志：`logs/runtime-regression-1-before-testfix.log`；
诊断原始输出：`logs/spawn-diag-578.log`、`logs/spawn-repeat-578.log`、
`logs/spawn-fixed-578-5.log`、`logs/close-high-diag.log`、
`logs/child-fds-scan.txt`。

### 3.2 恢复正式 576 后的结果

临时诊断包安装→恢复正式 576（同签名允许降级）并冷启动登录后重跑：

- `python3 runtime_regression.py --rounds 1`：**8/8 status=0**，`Failures: []`；
  日志 `logs/runtime-regression-1-after-testfix.log`。
- `python3 runtime_regression.py --rounds 10`：**80/80 status=0**，
  `Failures: []`、`RC=0`；每轮八项全部通过；日志
  `logs/runtime-regression-10.log`。

十轮中每项的输出要点：

- `converted_socket`：fd 6 retained True / fd4,5 retained False，
  inherited socket + CLOEXEC EOF PASS。
- `execsocket`：PASS inherited socket and CLOEXEC EOF。
- `port_limit`：Mach queue full、timeout、receive、resend PASS
  （超时约 0.025 秒）。
- `kqueue_poll_idle`：每轮 `empty poll wakeups in 300 ms: 0`，
  `100 reactivations passed`，queue alias/raw I/O/disable/enable/delete PASS。
- `macos_host_stats`：host_statistics / host_statistics64 / CPU tick /
  process count 等输出通过。
- `p1_compat`：sandbox ELOOP(62)、msync 17→EINVAL(22)、
  msync_nocancel、fdatasync、restricted xattr、ENOTSUP(45) 等全部符合预期。
- `spawn_inheritance`：十轮都是
  `[True, True, True, True, False, False]`，status=0。
- `parent_exit_events`：PASS parent NOTE_EXIT and socket EOF。

## 4. 应用级与稳定性冒烟

| 项目 | 结果 |
|---|---|
| Siri `com.apple.siriactionsd` 120 s | 开始/结束都 `state=not running, runs=0, last exit=(never exited)`；无重启循环，但服务未运行，不能当作已充分验证 |
| WidgetKit | 桌面时钟/日历/天气可见；`chronod` 状态 `state=running, runs=1`；见 `logs/chronod.txt` |
| GPU | Safari 打开 apple.com 正常显示并成功触摸滚动；`gpu-host.log` 的 device lost/no room/fatal 为 0 |
| 文件 I/O | 16 MiB 写+fsync、复制验证、zip 64 文件解压、SQLite 5000 行 + integrity_check=ok、500 文件创建/5000 stat 全部通过；见 `logs/file-io.log` |
| ChatGPT 启动 | `open -a ChatGPT` 后耗时约 1–2 分钟才到主界面，期间长时间白底 OpenAI 动画；是否回归未知 |
| ChatGPT 正常退出 | `osascript quit` 后主进程消失，但 20 秒宽限期后 4 个 Helper 仍在；见 `logs/helper-exit-watch-646.log` |
| Helper 崩溃 | 当前 `ikernel.log` 中 33 条同 PC 的 Codex (Aperitif) signal 11；见 `logs/helper-signal11.log` |

ChatGPT 没有登录（无法测试真实长对话、流式回复、退出重开 10 次）。
WidgetKit 控件交互、app 安装、睡眠唤醒、内存压力、2 小时长稳未做；
按用户要求只做 5 分钟轻量观测，见 `PERFORMANCE.md`。

## 5. 复现命令（guest）

```sh
cd ~/Documents/iDroid-Handoff/device-validation-next/tests/guest
python3 fs_semantics.py
python3 runtime_regression.py --rounds 1
python3 runtime_regression.py --rounds 10
```

`workqtest` / `pathtest` 在主机解包 `FS-device` 后：

```sh
sh run-fs-device-check.sh <serial> .
```

（上传材料中设备序列请用新占位符替换。）
