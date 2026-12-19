# P1 回归审查

[交接首页](../../AGENT_HANDOFF.md) · [测试结果](results.md) · GitHub 版本 `25b24ed`

以下四项描述修复前的状态，行号对应审查时的源码。后续处理见[稳定性报告](stability.md)。

## 需要复核的四条路径

1. **压力恢复后仍可能交付旧警告**。kernel/proc.cpp 1488–1502 先发布等级再唤醒观察线程。kernel/kevent.cpp 1016、1057、1091 在观察线程扫描时才清除旧通知，1632–1636 的消费路径直接取 p_pending。仅订阅 WARN，先将 20% 警告排队，再发布 80% 正常。消费先于扫描时取到 2，先扫描时没有事件。该行为违背本次改动声称的只保留当前状态，是否要求保留历史边沿仍需对照目标系统。建议先确定契约，按当前状态语义在交付前核对最新等级，并保证撤销后能正常清除队列可读状态。测试普通队列和工作队列的禁用、重启、删除和后续再次告警。
2. **套接字转换后仍可能被子进程继承**。kernel/proc.cpp 842–860 依靠 inode 和类型防止误关，kernel/bsd_net.cpp 1629、1698–1713、1878–1897 在特定本地 UDP 低端口路径替换了对象并保留关闭标志，未同步更新该登记。用真实 datagram socketpair、dup2 和恢复标志模拟替换，再执行实际清理函数。旧版普通、替换、显式继承三类均保留，新版结果为关闭、保留、保留。属于修复遗漏，不能据此推断 Electron 所有残留进程的原因。建议仅在确认原对象已被登记且转换成功时迁移登记，包含每个别名。普通 fd 复用不能迁移。需要设备验证实际 UDP 转换、spawn 和端口再绑定。
3. **线程 CPU 持续为零**。kernel/signals.cpp 849、933 和 kernel/thread_usage.h 按线程号模 4096 直接映射。模拟 20、4116、33 三个线程均每 200 ms 使用 100 ms CPU。首次预热后连续三轮得到 0、0、500，单位为千分比。前两个线程互相挤掉了基准。建议按线程生命周期保存采样，或改为有冲突处理的有界缓存，补测线程号复用和多观察者。此项影响读数，不表示线程实际降载。
4. **内存峰值可倒退**。kernel/mig.cpp 704 用历史 RSS 峰值与当前 footprint 的较大者填写 footprint 峰值。固定 RSS 峰值 100、匿名页 80，交换量从 60 降到 0。旧版返回 100、100，新版为 140、100。旧版数值也只是 RSS 近似。建议按被查询进程和生命周期维护实际观测高水位，区分父子及远程目标，不共享跨进程峰值。

## 设备放行条件

- kernel/ipc.cpp 4034–4103 的满队列阻塞改变了原有时序。无超时发送若依赖同一线程释放队列，可能停住。先执行 msgtest 与 psettest，再验证端口销毁、接收方退出、信号中断与应用反复启动。现有测试二进制只完成交叉构建。
- kernel/bsd_fs.cpp 911 暂拒 RESOLVE_BENEATH，不能从普通读写通过推断所有备份和同步软件兼容。保持路径约束，实测带属性复制、符号链接、受限路径和沙箱扩展。kernel/bsd.cpp 3698 的路径解析错误现在会传给应用，核对调用方是否能处理。
- kernel/bsd_fs.cpp 2646 新增真实 fdatasync，kernel/bsd.cpp 3459 改变同步标志处理。需要比较相同数据库写入、应用保存和刷新场景的尾延迟、错误码和重开后内容。此前 WidgetKit 测试只覆盖固件配置，需验证刷新、后台退出和 Siri 重启次数。

## 历史对照输出

测试提取生产代码，控制事件顺序及输入。首行和第二行的 retained 顺序分别为普通关闭、转换后关闭、显式继承，1 表示保留。
### p1-runtime/review/ab.log

```text
fe19d14 socket retained (plain,converted,inherit)=1,1,1 peak=100,100
9aafeed socket retained (plain,converted,inherit)=0,1,1 peak=140,100
cpu round 0: 0 0 0
cpu round 1: 0 0 500
cpu round 2: 0 0 500
cpu round 3: 0 0 500
P1 recovery: scan_before_collect=0 published=1 delivered=2
P1 recovery: scan_before_collect=1 published=1 delivered=0
```
