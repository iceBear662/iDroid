# iDroid 内核交接

请先看[审计修复进度与下一步](KERNEL_PROGRESS.md)。[日用优化路线](docs/handoff/daily-kernel.md)记录了审计之前的工作。

**当前候选为本地分支 `codex/helper-exit`，基于 `codex/stable` 的 `e78aebb`。** 设备版 575 已完成上一轮基础验收。新候选尚未部署。请先读 [AGENTS.md](AGENTS.md) 和[本轮复现与验收步骤](docs/handoff/helper-exit.md)。[上一轮记录](docs/handoff/results.md)保留供对照。

| 阶段 | 本地提交 | GitHub 提交 | 阅读材料 |
|---|---|---|---|
| 原始派生分支 | 3967803 | [3967803](https://github.com/iceBear662/iDroid/commit/3967803) | `experiment/upstream-59f5cea-electron` |
| WidgetKit、Siri 和统计 | b65be9d | [e0e0165](https://github.com/iceBear662/iDroid/commit/e0e0165) | [缓存隔离与服务依赖](docs/macos-widgetkit-stats.md) |
| kqueue 就绪状态 | fe19d14 | [6bc3571](https://github.com/iceBear662/iDroid/commit/6bc3571) | [空唤醒分析](docs/macos-kqueue-cpu.md) |
| Mach 消息队列 | 4fc3ffd | [7439bc9](https://github.com/iceBear662/iDroid/commit/7439bc9) | [P0 交接](docs/handoff/p0.md) |
| 进程、统计和事件 | eebfbbf | [de2627f](https://github.com/iceBear662/iDroid/commit/de2627f) | [P0 交接](docs/handoff/p0.md) |
| 压力、文件系统、沙箱和系统调用 | 9aafeed | [25b24ed](https://github.com/iceBear662/iDroid/commit/25b24ed) | [P1 交接](docs/handoff/p1.md) · [回归审查](docs/handoff/review.md) |
| 稳定性修复 | 63c644c | [c8f568a](https://github.com/iceBear662/iDroid/commit/c8f568a) | [改动与剩余风险](docs/handoff/stability.md) |

连接器重新创建了六个提交，各阶段的源码树已逐一核对。历史文档中的本地提交号按上表换算。远端已包含全部阶段，无需再叠加旧补丁。最近的内核源码树为 `027a21ad4881a7058681a3c6912bea28cd51326b`，后续文档提交会改变仓库树。

## 下一位 Agent 的工作顺序

1. 按[构建说明](docs/building.md)和[开发说明](docs/development.md)准备隔离实例。先验证 Mach 队列、端口销毁、压力通知、UDP 转换和线程退出。记录代码版本、构建参数、设备、宿主版本和每项退出码。
2. 在匹配版本的 macOS 客体运行[八项回归](tests/guest/runtime_regression.py)。失败先单项复现，对照[旧设备基线](docs/handoff/guest-baseline.md)。不要把旧设备当作 P1 实测。
3. 对照同一设备上的空闲、流式回复、窗口切换、退出重开和睡眠恢复。记录 CPU 时间差、RSS、内存峰值、残留助手、保存延迟和数据重开结果。确认 WidgetKit 实际刷新与控件执行，跟踪 Siri 相关进程启动次数。不要通过禁用组件掩盖重试。
4. 对未通过项目保留复现条件，先写回归再改代码。优先处理卡死、数据损坏和应用退出失败。系统调用按应用真实失败路径核验，[静态清单](docs/handoff/P1-syscalls.csv)仅供筛查。

进程共享布局有变化。比较或回退需用对应版本完整冷启动，勿混用新旧组件。可用 `25b24ed` 对照最近的稳定性改动，或用 `3967803` 对照整个系列。未经设备验证，请勿将候选版标为日用稳定版。
