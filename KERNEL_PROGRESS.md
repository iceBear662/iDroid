# 内核审计修复进度

审计索引在交接根目录 KERNEL_DIFF_AND_AUDIT.md，基线 c94e18b，源码 daily-kernel/src，分支 codex/helper-exit。当前设备 575 与本分支不同。按用户要求暂不编译、跑测试或部署。下文“已改”仅指源码和静态审查。每个改动与本记录一同提交，用 git log --oneline -- KERNEL_PROGRESS.md 查对应版本。继续前先看 git status，保留未提交工作。

## 接手点

本轮续修已到 d0e1cfd。读文末的 P0-6 和 IOKit、网络记录。GitHub 只更新 codex/helper-exit，GitHub 为按阶段发布的源码树快照，详细提交在本地分支和 audit-p0/audit-p0.bundle。continuation/github-checkpoint.txt 在推送并核对后记录本地提交、远端提交、共用树三个字段。先核对 git status 和远端 SHA，远端若有独立写入先合并，禁止强推。

优先继续复核 fork 后远端窗口、SETEXEC 的宿主线程和映射清理、IOConnect 自动清理时的地址归属。继续追踪 Antigravity 的 scaler、hostlink、文件系统与 fwprep 修改。网络发送控制记录当前上限 1 MiB。下一阶段需覆盖并发退出、退场后立即再打开、失效用户页、不同宿主页大小和内存压力。所有新用例均未运行。

前一轮源码从 c94e18b 至 cc7ad41，共 16 次源码提交。按模块看下面的逐项记录。固定交接目录的 audit-p0 保存本轮快照，daily-kernel 下旧的补丁和包截止 c94e18b。最新源码和进度以分支为准。不能混用旧内核与新 GPU 宿主，后续设备验收须配套冷启动。

| 审计项 | 进度 | 仍需处理 |
|---|---|---|
| P0-1 | 源码已改 | 宿主嵌套信号和世界切换实测 |
| P0-2 | 直接定位栈式接收等四项已改 | 非对齐缓冲、连续接收、坏地址、启动失败 |
| P0-3 | 发送快照、接收映射失败、回复边界、短接收及写失败清理已改 | 核对 OOL 上限及动态内存峰值、MIG 服务内 OOL、并发地址/名称复用及死名转换压力测试 |
| P0-4 | 访存原语、Mach 头、select/poll、sysctl、spawn、exec、wait4、Mach 接收和 kevent 部分路径已改 | 排查 signals、proc 剩余入口和 vm 回收环 |
| P0-5 | 线程对象生命周期、事件 worker 重试、ulock、sem 中断、exec 停线程已改 | 并发退场、SETEXEC、共享锁、故障注入及设备验证 |
| P0-6 | fileport、IOSurface、远端分配、共享池、互斥锁及 IOKit 已有源码修复 | fork 地址继承、并发回收、IOKit 退场和映射复用、fileport 降级路径及压力验证 |

5ccedb5 之后的续修见文末。Mach 接收回写、栈式放置、kevent 事件与工作线程回调访存已改。P0-5 本轮从 853f587 续修。下一步先复核文末的 exec 退场、共享锁及恢复验证事项，再查 kernel/signals.cpp 及 kernel/vm.cpp 回收环。head、tail、busy 是共享原子字，不能简单用普通 memcpy 代替。继续暂缓编译验证，逐项维护本文档。

审计正文还包含路线表没有单列的 P0。加载器栈空间及普通文件持久化已改。共享锁持有者死亡后的结构一致性、静默期超时和混合尺寸碎片压力仍需独立处理。未运行任何测试，git diff --check 仅用于检查补丁格式。当前新增用例在 msgtest、keventactivetest、fileporttest、iosurfacetest，恢复验证后先检查独立宿主程序链接、冷启动和应用启动，再进行压力测试。原始审计文件保持不变。

## 优先队列

1. P0-1 嵌套信号与宿主影子调用栈。
2. P0-2 Mach 事件接收边界、工作循环首次启动、事件表回缩。
3. P0-3 IPC 锁外 OOL 快照、接收映射失败和 Reply 容量。
4. P0-4 客体访存保护，覆盖信号、进程、回收环、sysctl 和 select/poll。
5. P0-5 并发 exec、信号量、worker 失败、ulock、线程端口生命周期。
6. P0-6 远端映射、IOSurface、共享池、互斥锁记录、IOKit 端口及 fileport。
7. P1 和 P2 逐项参照审计第四节。未在下方记录的子项均待处理，不能据此宣称整组完成。

## 逐项记录

- P0-1 已改。entry.S 在 ThreadHost 魔数匹配后比较中断时 TLS 和宿主 TLS。已在宿主时保留当前 x18，客体进入仍加载宿主 x18。返回仍交由 rt_sigreturn 恢复寄存器。待测嵌套 SIGCHLD、缺页恢复和快速 SVC 切换窗口。下一项 P0-2。

- P0-2 已改。kevent_id 在队列锁内启动事件线程，尾部回缩同步限制空槽提示。IPC 与 kevent 共用 trailer_size，按底部对齐损耗预扣可用容量，拒绝环绕长度，保留 MACH_RCV_LARGE 重试语义。待测不同 trailer、非对齐地址、多消息连续投递、仅使用 kevent_id 的首个计时器与槽位复用。仍需 P0-4 处理失效客体地址。下一项 P0-3。

- P0-3a 已改。MIG Reply 按剩余容量检查普通字段和预写 method，超限时改发完整 KERN_RESOURCE_SHORTAGE，连 36 字节都放不下则返回零长度。IPC 发送端检查栈回复长度，简单错误回复不再访问空的首描述符并释放 notifier。待测 35/36、4608 字节边界、IOKit 注册失败和复杂回复权利归属。下一项 OOL。

- P0-3b 已改。OOL 数据及端口数组映射失败时返回 MACH_RCV_BODY_ERROR | MACH_MSG_VM_SPACE，清空失败描述符，保留其余已交付内容。端口数组延后到映射成功才安装名字，跨锁校验代次，失败释放在途权利。kevent 同步保留部分回复。msgtest 增加两类失败注入，尚未执行。需重点回归混合描述符顺序、端口转移、并发销毁及失败后再次收发。下一项发送端快照。

- P0-4 基础设施已改，供 P0-3c 使用。增加无栈帧的 idroid_guest_memcpy 和限制客体范围的 guest_read，沿用现有缺页和 SIGBUS/SIGSEGV 恢复区。用于 Mach 向量及旧式发送头，纯接收不再读取发送头。失败时必须丢弃部分输出。待测跨页、末尾 0 到 15 字节及远端映射缺页。其他客体读写尚待推进。

- P0-3c 已改。mach_msg 在锁外读取独立内联快照。普通消息排队前先检查描述符和队列容量，再在锁外复制 OOL 数据与端口数组，重入锁后复核目标代次、权利和容量。失败不移交权利。原始地址仅供成功后的释放路径使用。内核自建回复仍使用可信来源。临时采用与单条内联消息相同的独立 OOL 总量上限（48 MiB 减 68），超限返回 MACH_SEND_TOO_LARGE。需核实大型应用兼容性、瞬时双份内存开销、并发改写及队列超时。五个独立宿主程序补充客体读取替身，msgtest 增加坏地址与超长输入用例，未执行。尚需审查 MIG 各服务自行读取的 OOL 地址和接收缓冲写入。

- P0-6 fileport 子项已改。仅对跨进程 pidfd_getfd 直接交付的描述符清 FD_CLOEXEC，失败关闭副本并保留 errno。内部传输 socket、共享队列及 codesign 不变。fileporttest 增加标志检查，未执行，仍需支持 pidfd 的设备覆盖直连。发送者提前退出和其余资源回收问题未解决。

- P0-5 线程端口子项已改。挂起、恢复、读取寄存器和远端信息查询在退休锁保护下登记读者，复用与解映射均跳过仍被引用的线程块。等待及 /proc 读取不持退休锁。临时挂起和恢复使用同一对象，处理失败回滚并在 fork 子进程重置读者。待测退出与查询并发、端口别名、TID 复用、连续挂起恢复、fork 后重用与退休表高水位。未改 kill_others、worker、ulock、sem。

- P0-6 IOSurface 子项已改。第一次 GPU 释放超时后保留槽位，在后续有共享 RAM 的创建操作中轮转重查，每 250 毫秒至多发起一次。宿主对探测请求不等待持有者退出。确认成功后在表锁内核对槽位和 ID，单一调用者负责清页并归还槽位。未添加轮询线程。无新创建时不主动回收，宿主一直不可达时仍保留内存。共享表布局和 GPU 协议有改动，需同时构建 gpu-host 和 ikernel 并冷启动。iosurfacetest 添加延迟释放场景，尚未执行。
- P0-5 信号量审计纠正。sem::wait 已经通过 shm::wait 使用 threads::BlockingGuard，不应重复添加。信号中断仍待修复。不要直接把信号量计数作为 location_wait，信号路径会增加该值，产生虚假令牌。

- P0-4 select/poll 已改。增加有范围检查的 guest_write。select/pselect 在等待前复制集合和超时，成功后回写结果。poll 保留客体标志快照，只回写 revents，处理等待期间解除映射的 EFAULT。待测跨页、无效地址、零长度、稀疏与密集集合和接收期间取消映射。pselect 信号掩码仍属待办。

- P0-4 sysctl 已改。OID 数组与名称先做长度限制及受保护复制，读写值与长度使用 copy_in/out，动态值写入失败不提前修改表。暂用 24 个 OID 分量、1024 字节名称上限，需核对边界和高频查询成本。未处理动态表并发写入。

- P0-3d 已改。MACH_RCV_LARGE 的容量和端口名在锁内取快照，解锁后用受保护写入返回，失败不出队。Mach 向量空辅助数据也走 guest_write。msgtest 补充坏地址短接收再重试用例。常规成功接收体、kevent 堆栈搬移仍需防并发解除映射。

- 审计正文第 4 节 P0 已改。loader::build_stack 移除随参数增长的 alloca，先核算字符串、三组终止指针与 16 字节对齐，在客体栈原位写指针表。超限不进入 dyld。释放最终宿主副本，避免重复 exec 留存。待测空参数、脚本解释器、hdiutil、长环境和临界大小。入口提前拒绝超限参数单独处理。

- P0-4 proc 参数已改。execve 路径走分段受保护读取。spawn/exec 在 begin_open_exec、改进程组及创建子进程前快照 argv/envp，沿用 kern.argmax 的 1 MiB 预算并计入指针槽。错误返回 EFAULT/E2BIG，所有父进程返回路径自动释放快照，子进程复制后主动释放。待测跨页字符串、空环境、脚本解释器、超量短参数、失败后再次 SETEXEC。

- 审计正文第 11 节 P0 已改。普通文件及目录的 fsync、F_FULLFSYNC、F_BARRIERFSYNC 调用宿主 fsync 并传播错误，阻塞时释放受限工作线程名额。保留特殊设备、管道、socket 及 fdatasync 语义。宿主 fsync 不保证等同 Apple 设备缓存刷新，屏障采用更强的完整刷新。需对照数据库提交、目录重命名、启动和安装延迟。B_sync 与自定义磁盘映射持久化仍待研究。

- P0-4 proc 附属数据已改。保护 coalition、persona、沙箱和端口动作读取，子进程发布前快照端口动作，wait4 状态与 rusage 及 spawn PID 使用安全回写。保留 macOS 原有的策略分支。待核对 launchd 大量端口动作及描述符长度。输出地址若在操作完成后失效，回写 EFAULT 时可能已经派生子进程或消耗退出状态，不应盲目重试。

## 续修记录（从 5ccedb5 接手）

- P0-2 已改。kevent 栈式 Mach 接收直接向对齐后的最终地址写入，去掉一次整条消息及尾部搬移。IPC 在出队前扣除对齐损耗，交付后才更新宿主游标。同步四个模拟接口，msgtest 新增非对齐短缓冲和连续两次投递用例。仅审阅源码和差异，未运行。下一项是 P0-3 接收写失败的资源回收。

- P0-3 / P0-4 已改。接收消息的头、描述符、正文、尾部和 OOL 使用 guest_write，日志取样用 guest_read。出队后写失败返回 MACH_RCV_INVALID_DATA，消息已消费，缓冲可能部分写入。按名称和端口代次撤回本次引用，锁外清理 OOL 映射，不激活未交付的 IOKit 注册。分配失败仍按 BODY_VM_SPACE 交付空描述符。msgtest 增加尾部保护页、合并引用、映射回收及游标用例，未运行。仍需测回复端口、MOVE_RECEIVE、SEND_ONCE、死名、部分写及多线程复用。按地址回收缺少映射身份校验，同代端口的同名权利若被其他线程移走再放回也不能可靠区分。后续需研究 VM 映射代次和权利发布时机。下一项 kevent 参数访存。

- P0-2 补漏。对照 scripts/test-host.sh 时发现 signalkevtest 也单独链接 kevent.o，已同步第五个 receive_into 模拟定义。未编译。

- P0-4 已改。entry.S 的受保护拷贝在余量恰好为 8 或 4 字节时使用单次对应宽度的加载和存储，避免把对齐的 dispatch 状态字拆成逐字节读取，也覆盖 Mach 头尾段。仍在原故障恢复范围内，不额外读写，不提供 acquire/release 语义。未编译，待测跨页、非对齐和并发状态切换。

- P0-2 / P0-4 已改。workloop_ctl 的 ID 和队列状态改用受保护读取。每次变更或投递使用同一状态快照判断过期与锁持有者，出错回报也用该值。注册读失败返回 EFAULT，投递时才失效的请求按过期路径移出活动链，等待重新触发。补齐五个宿主测试的访存替身及坏地址用例。未运行，待测持有者切换、解锁唤醒和失效后重新注册。

- P0-2 已改。workloop_collect、workq_collect 和 workq_apply 在队列表无可用槽位时停止访问，避免用 -1 索引。内部收集返回空批次，保留数据区容量并初始化 pending。内部接口无法回报注册失败，耗尽时本批变更仍可能未应用。待测满表和释放后再调度，未运行。

- P0-4 已改。kevent、kevent64、kevent_qos 和 kevent_id 改用受保护的事件数组读写。超时与数据容量的坏地址路径释放队列引用，拒绝负计数、非法纳秒和无法表示的超时，剩余时间按秒与纳秒分别计算。worker 内部变更表读失败停止读取后续条目。keventactivetest 增加地址错误、超时溢出及引用回收用例，未运行。待测时间边界及现有应用是否依赖非规范超时。事件投递失败时前面的变更、已出队消息或一次性事件可能已消费，不保证重试。下一步检查 worker 回调列表写回。

- P0-2 / P0-4 已改。workloop 和 workq 回调数组、队列 ID 改为保护写入，数据区上限防回绕。写失败时不进入本次回调，清理本次服务者绑定，保留其他线程的绑定；有剩余活动项时由 workloop 看门狗复查。keventactivetest 补入无效回调地址和重新激活用例。未运行。收集后写失败仍可能丢失已消费事件，需跟进 worker 栈被并发撤销、持续写失败重试及 Mach 消息已交付但外层事件写失败的清理。下一步 P0-5 worker 创建失败。

## P0-5 续修（从 853f587 接手）

- POSIX 信号量已改。shm::wait 内已有 BlockingGuard，不重复计数。等待零值时检查线程终止及未屏蔽客体信号，返回 EINTR，不通过递增计数唤醒。可用令牌优先，每次 post 只唤醒一人。信号恰在入睡前到达时靠 500 ms 限时复查，代价是空闲等待者每秒最多约两次超时复查。semtest 补充中断和令牌优先用例，未运行。待测跨进程竞争、信号与 post 同时发生、待机功耗。

- ulock 私有 unfair lock 已改。512 个固定地址槽改为哈希桶，每次阻塞用调用栈节点登记，退出按节点摘除并只统计同一地址，fork 后清空桶。旧版 ulock_wait 按 32 位微秒参数扩宽后换算，wait2 仍接收 64 位纳秒。待测超过 512 个地址、同桶碰撞、超时及中断退出。并发 exec 清空旧进程栈节点前必须先解决兄弟线程退出。未编译或运行。

- worker 事件派发已改。栈映射或宿主线程创建失败后，事件请求连同原预约保留在待处理队列。已有线程可先取走，计时线程在 100 ms 后取仍可派发的请求，每轮最多一次，不抢受限线程名额。fork 和 exec 清理重试标记。workqtest 加入连续两次创建失败、仅激活一次的 manager 用例，单独给该测试的 kevent 对象接入宿主指针替身。未编译。需测普通事件、workloop、fork、持续资源不足与延迟。普通非事件新请求的失败策略未变，计时线程本身启动失败及超量重复预约仍需核查。

- 64 位 ulock 已改。私有类型 5 在同一锁内检查完整值并登记独立等待字，唤醒先标记再通知，等待返回摘链后才释放栈。共享类型 4/6 保留跨进程 futex 键，每次最多睡 100 ms，按单调时钟扣减总超时，重新读取完整值。共享方案只能限制高位变化漏唤醒的时长，仍有轮询成本，不能捕获变化后又恢复原值的瞬态。未实现 ULF_WAKE_THREAD 或优先级继承。workqtest 增加阻塞入口强制修改高位的用例，未运行。待测多等待者、并发超时和跨进程别名。

- 多线程 exec 已改。execve、内部替换及 SETEXEC 关闭新客体线程准入，兄弟线程在客体信号、系统调用返回、初始挂起或 worker 空闲点确认暂停。全部确认后一起退出，等待从 live 表移除再重置。保留宿主辅助线程的工作队列锁及退休表锁。SETEXEC 在进程属性修改前完成停线程，文件动作后清理旧队列。活跃线程登记溢出、正有线程启动或约一秒内未全部确认时，放弃替换并恢复已暂停线程，系统调用返回 EBUSY，内部磁盘挂载助手可返回原调用者。workqtest 增加不可暂停线程触发回退及第二次成功的用例，未运行。
- 重点风险。未执行设备验证。回退可能已打断等待或导致并发创建返回 EAGAIN。提交退场后必须等活跃表清空，尚无异常停滞恢复。需覆盖非主线程 exec、挂起与恢复竞争、不可中断 I/O、Mach 端口销毁、已有 host helper、旧 Worker 堆对象及线程端口清理、SETEXEC 的 fd 与 kqueue 语义。恢复验证时优先跑 workqtest、semtest、threadinfotest 和 spawn 相关 ABI 用例。

- P0-5 退场及审计第 6 节关联的 worker 计数已改。工作池跟踪已分配描述符，创建失败同步摘链，exec 退场后释放旧池。WakeBatch 在锁外发唤醒期间持有引用，避免线程先退出导致悬空。bsdthread_terminate 释放活动计数、线程数、manager 忙状态及 workloop 服务者，避免占住后续请求。fork 子进程仍丢弃继承的池指针，不遍历可能处于修改中的父进程链。未运行，待测交接与退出并发、线程端口改名、反复 exec 后宿主占用和引用计数开销。

- P0-5 创建失败补充。worker 和 bsdthread_create 改用可返回资源不足的线程端口分配，名字不足时销毁未交付的线程对象。worker 栈保护失败及宿主描述符内存不足时回收映射，启动参数分配失败走已有失败清理。msgtest 在名称表耗尽时检查任务拥有的线程数不增长。未运行。线程端口重新铸造及其他不可失败的内核对象分配路径仍沿用原策略。

- P0-5 辅助线程启动。kevent 逐个记录 timer、epoll 和进程观察线程成功状态，部分失败时返回宿主映射错误，重试只补未成功部分。先确保事件重试所需的 timer，fork 后重建，exec 保留。keventidletest 注入第二个线程创建失败并检查重试次数，未运行。内部 workq_apply 无返回错误通道，若连 timer 都无法启动仍需后续调用重试。

## Antigravity 交接与阶段快照

- 853f587..892277d 共 8 次 P0-5 相关提交。GitHub 工作分支 codex/helper-exit 的 349e3c5 对应本地 892277d，树 7c1d568889b34eb6e4f90e2c38d0e212ef8578c6。Git HTTPS 无写凭据，使用 GitHub 连接器按阶段生成快照，后续以远端最新 SHA 为父并核对树、非强制更新，勿用本地不同历史强推。codex/stable 未改。
- 接入 agy/p1-quick-fixes 的 4b18fb9..32731fb，共 49 个原始提交，85 个文件，与 892277d 的新增差异无重叠。已读交接记录并对八批差异做首轮静态筛查，重点审阅 kernel、JNI、Android 通道、guest、GPU 和 fwprep 的初始化、I/O 及边界处理。并非逐行验证通过。原始交接在 agy-fixes/README.md。Antigravity 记录了本地单测、Android 交叉编译和链接，没有运行目标 ELF，Apple 专有框架组件未验证。其记录不覆盖本分支合并结果。
- 优先处理 hostlink 的条件变量重复初始化和音量流短写，再复查网络接口缓存失效并发、分片读取、显示及 Android 通道生命周期。后续按原审计继续。每个改动同提交更新本文，暂不运行测试。

- 复审 5dccd87 已改。hostlink 的静态初始化条件变量不再作为 pthread_cond_init 目标，单调时钟对象单独初始化。属性设置或初始化失败时使用独立的实时时钟条件变量，所有等待、广播及截止时间共用同一选择。待测时钟跳变、初始化失败及并发首帧，未运行。

- 复审 4a93556 已改。音量桥向 Android 的流式 socket 统一发送重连回放和普通 8 字节记录，保留短写偏移，最多保留正在发的一条和最新一条。断线清空两端的局部状态，不把旧前缀发给新连接。驱动输入失效时退出轮询。反向驱动通道是 SEQPACKET，沿用原策略。待测短写、EAGAIN、切换客户端与音量风暴，未运行。

- 复审 fce74ea 已改。路由变更、fork、exec 使用带序号的失效标记。接口查询完成后只在原缓存状态未变时发布，避免慢查询在失效后重新写回旧接口。秒级间隔改用严格小于，正/负结果的最长寿命分别为 2/1 秒。正在查询的调用仍可能返回切换前结果。待测双网卡、IPv6 链路本地地址、VPN 切换，未运行。

## P0-6 续修

- memobj 本地和远端映射检查文件偏移与长度是否能用 off_t 表示。扩展后备文件失败时不再发布超出文件尾部的映射，释放临时引用和文件描述符，避免后续访问 SIGBUS。memobjtest 新增大偏移用例，待测文件扩展失败与并发增长，未运行。

- P0-6 远端映射落地保护已改。目标端在 VM 位图锁内一次检查并占用整段，再执行远端映射，失败回滚标记。已有任一活页（含无访问权限页）就拒绝替换。memobjtest 新增中间页保留哨兵用例。未运行。此处只保护落地，发起方还需跟踪已发布地址，且显式覆盖与异常退出并发需要继续验证。

- P0-6 远端窗口尺寸和对齐预检提前至文件扩展前，稀疏掩码按本地分配器处理，回绕仍保证对齐。补充 4 GiB 请求与不可满足掩码的拒绝用例。仅静态检查。

- P0-6 远端分配改为按目标任务延迟创建 28 KiB 位图，首次缺页后保留占用，回绕查找完整空段。非零固定地址限定在窗口内并拒绝冲突，保留零地址旧用法。仅成功撤销后归还整页，任务退出使旧发布者失效。新增跨任务、待落地、落地后冲突和释放复用用例。并发发布时保守保留地址，仍需复核回收及 exec/fork 继承。未运行。

- P0-6 死任务扫描在 IPC 查询前记录代次，取得窗口锁后复查，避免取消复用任务号的新请求。exec 重置映像时取消旧延迟槽并清掉窗口，普通 fork 不走这条路径。补充未触发缺页即 exec 的源码用例。未运行。

- P0-6 shm 大块池改为按地址排序、最小适配、按页拆分和双向合并，末端空闲段可原地扩展。合并后取消已打孔标志，锁外清除旧块头及首页数据，避免把上个使用者内容交给普通 alloc。shmtest 补齐脏页、单页余量和双侧合并场景。未运行。小块类与大块仍分池，真实耗尽策略未改。

- P0-6 psynch mutex 由永久占槽改为按哈希桶查找并回收空槽。等待者跨宿主睡眠持有槽，最后一个等待者吃完最后一次授权才归还，提前授权不丢失，无人等待时跳过唤醒。cvwait 传递交接失败。补充相同哈希桶 8192 个地址和两次提前授权的用例。4096 个同时活跃地址的上限保留，需实测高争用下锁开销，未运行。

- P0-6 IOSurface 清页验证后才能归还槽。打孔失败改用分段 pwrite 清零，失败保留占用且仅重试清页，避免重复请求 GPU。iosurfacetest 增加释放时 RAM 暂不可用的场景，未运行。持久故障仍会占用 RAM，等待后续创建再试。

- P0-6 fileport 默认经初始进程保有私有队列和套接字，避免仅支持 pidfd 的路径依赖发送者存活。核对本进程持有的键与 fd，回复失败撤销中继引用。补充默认配置子进程先退出、继承队列用满后的普通文件用例。中继启动失败仍允许 pidfd 降级，该路径不能保证发送者退出后可用。额外成本为一个阻塞线程和私有端口存储往返，未运行。

- P0-6 IOKit 在分配连接、请求 GPU 及连接软件包守护进程前检查设备代次和 HID 客户端类型，避免不支持的请求留下记录及 fd。若 GPU 服务同时需要守护进程且后者失败，回退 GPU 打开。共享事件专用路径保持原样。未运行，继续处理已成功创建的对象寿命。

- P0-6 IOIterator 使用 Mach 端口代次和 ID 作为键。创建时轮询至多两个旧键，仅清理全局端口已消亡的迭代器、对象数组和对应匹配记录。查找、翻页、重置与回收共用迭代器锁。fork 子进程不遍历可能中断的父容器，继承页仍待进程退出释放。补充代次及销毁用例，未运行。无后续创建时保留尾部对象，普通 IOConnect 仍需单独处理。

- P0-4/P0-6 IOKit Reader 对固定宽度、字符串、4 字节补齐、异步引用和标量数组做剩余长度检查，先确认输入容量再分配。截断请求与超大标量计数添加到 iokittest，未运行。继续检查回复写入和连接生命周期。

- P0-4 IOKit 两个注册表缓冲区、GPU、软件包守护进程及两处 HID 结果均改用 trap::copy_out。目标页不可写时返回 kIOReturnBadArgument，不声明已写入。补充只读 GPU 输出页用例，未运行。跨页部分写入不保证回滚。

- P0-6 IOConnect 普通连接用全局端口代次区分，与 GPU 共享事件标签分离。显式关闭时从索引摘除，等最后一个在途请求返回再清理 GPU、HID 与守护进程资源，槽位归还空闲链。后续打开时复查至多两个旧端口，无后续打开时仍可能保留尾部。FastPath 的映射、读取和显式解除映射共用分段锁。延迟清理不主动解映射可能已被复用的 HID 地址，因此异常关闭后该映射可能保留至进程退出。新增端口代次源码用例，待核对并发关闭、fork/exec 和映射复用，未运行。

- P0-4 HID FastPath 在共享传感器锁内只获取 116 字节快照，解锁后通过保护写入复制事件，最后用释放屏障和可恢复的单字存储发布长度。用户撤销映射时返回错误。已补独立宿主桩，未运行，需要设备确认信号恢复和并发读序。

- P0-6 IOKit reset_after_fork 同时清除旧 HID 队列、通知名、owner 和 EvGlobals 地址。EvGlobals 在 HID 锁内只发布成功分配的地址。普通 exec 和 fork/spawn 已走该入口，SETEXEC 原路径没有完整重置 GPU/IOSurface/IOKit，不能直接重建仍有后台线程使用的锁，留待复核。未运行。

- Antigravity fce74ea / P0-4 复查 connectx。保留 WebKit Networking 对 IPv4/IPv6 UDP 443 的既有策略，端点、套接字地址和 PF_SYSTEM 控制 ID 使用有界快照，写回连接标识和字节数使用 copy_out。网络操作成功后如输出失败只返回 EFAULT，不回滚已建立的连接。socktest 加两种读取失败，未运行。

- P0-4 accept、getsockname、getpeername 和 recvfrom 先快照地址容量，使用对齐的内核临时缓冲翻译地址，按原容量安全写回并返回实际长度。accept 输出失败在登记 socket 元数据前关闭新 fd。补充短缓冲与长度故障用例，未运行。recvmsg 和控制数据另查。

- P0-4 sendmsg/recvmsg 快照消息头与 iovec，常见 8 项以内走栈。发送控制数据限制在 1 MiB 以内并完整快照，控制 socket 不再直接拼接客体指针。接收端先翻译控制数据，地址、长度、标志或控制记录写入失败时关闭已收取的 SCM_RIGHTS。补充三种输入故障用例，另用管道 EOF 检查输出失败后的描述符回收，未运行。异常输出可有部分可见，仍需关注并发关闭及描述符复用。

- P0-6 fork 在子进程建立后、接受远端分配前导入实际 VM 位图中已占用的窗口页。未落地的父任务请求不复制，空窗口不分配共享位图。IPC 仅在继承完成前拒绝远端映射，普通 spawn 不经过该门控。补充 IPC 门控、继承页冲突及任务号复用用例，未运行。父任务尚未落地的延迟映射如何继承仍需单独定义。

- Antigravity 6408324 / 48a4a23 复审。重叠缩放与镜像先检查所有平面能否原地逐行搬移，需要快照时只复制可见像素，忽略大块空洞、行尾填充与扩展像素，分配失败在首次写入前返回。普通复制仍走逐行路径。补充带行填充且色度偏移不同的 8/10 位 YUV 重叠对照用例，未运行，实际内存收益待测。

- Antigravity 4a93556 续审。音量监听在文件锁内完成首次绑定与监听，仅连接明确被拒且节点未变才移除旧套接字。队列满、资源不足、过长路径及加锁失败时不触碰现有节点。扬声器线程创建成功后才原子发布所有者。未编译或运行。

- 音量桥接监听错误不再持续唤醒，accept 资源不足退避 250 ms，仍接收驱动与已连接客户端事件。扬声器客户端无效时清理，监听异常退出路径待复核。未运行。

- 复查音频退场。仅停用异常监听 fd，保留正在使用的音频流和音量连接。可选 TCP 监听 500 ms 后重新绑定，不关闭 POLLNVAL 指向的已失效监听号。Unix 监听失效需下次重新打开设备恢复，未运行。

- 实机准备新增 scripts/check-padlab-apk.py。对比可信基线与候选 APK 的包名、签名和递增版本，拒绝官方包，检查 ZIP、ARM64 内核、GPU 与 macOS 组件并输出摘要。只做离线预检，不会安装。尚未运行，仍需核对构建来源与配套版本。

- audiolinktest 加入失效路径接管、音量重放及保留现有监听节点三个场景，使用私有临时目录。未运行。

- 新增 PADLAB_DEVICE_CHECK.md，基于 575 单独列出同树构建、独立签名、冷启动、80 项次客体检查、助手残留及回退条件。未安装、未执行测试。当前候选仍需构建验证。

### 2026-12-20 本机部分测试记录（源码 b233349，非新版实机验收）

误将询问进度理解为恢复测试，已中止。保持暂停编译、测试和部署。原始日志仅存交接目录 continuation/local-b233349/。

- Android 翻译 14 项通过，check-translations 与 triagelogtest 退出 0，部分语言资源仍缺项。
- tests/host Python 发现运行 73 项。unittest 报 10 次失败、14 次错误、14 项跳过（含子测试，不能直接相减）。14 次错误涉及 cc/c++，xcode-select 提示缺开发工具，4 次 IPA 预检失败也有该提示。6 次 DNS 失败涉及 Java 移动 saved-dns 时 AccessDeniedException，原因待查。
- gpu/perf 12 项通过 11 项。test_unreadable_file 期望 EACCES，实际读取成功。需区分临时文件权限与客体文件系统语义，未据此修改内核。
- scripts 测试中断，无完整结论，清理时出现目录非空错误。恢复后需单独重跑。
- 未构建内核或 APK，未启动本轮客体 8 项回归。历史 575 的 60 项次通过仅适用于旧版。当前候选未通过实机前验收。

### 2026-12-20 恢复本机自动测试（ac0e1ba，与 b233349 仅进度不同）

用户已允许补齐本机开发环境并运行测试。以下取代上一条暂停状态。未编译整套内核、未打包签名、未安装。工作分支尚未通过实机前验收。日志、独立环境和复跑说明在交接目录 continuation/local-b233349/README.md。只上传摘要。

- 使用现有 Zig 0.14.1 增加隔离的 cc/c++，DNS 测试用本地接口声明链接系统 CoreFoundation。没有安装完整 Xcode。按 gpu/sources.lock 取 reims-vgpu 35ae0d81，应用涉及测试头文件的补丁，选用 c66e198 的父提交 e541b520 的 gpu-host.cpp 作旧实现对照。整套 GPU 补丁试应用遇到 jemalloc 冲突，不用于构建，完整 GPU 构建仍需核查。
- scripts-retry.log 49/49 通过，Bash 3.2 语法检查通过。翻译 14/14、资源及日志脚本此前通过。host-final.log 共 73 个方法，69 通过，3 个 DNS 方法共 6 条失败（含子测试），1 个 Linux pidfd 跳过，0 error。13 项 GPU 信号及生命周期含历史对照均已运行。初次 Xcode 相关编译错误和 IPA 预检失败未再出现。
- 更正前次 DNS 判断。失败在 Files.createLink，非文件移动。三个临时目录内独立 os.link 均报 EACCES。dns-filekey.py 在测试进程内改用打开的 FileChannel 固定旧文件并对比非空 fileKey，11/11 通过，仅作补充，原测试与生产代码未改。gpu-retry.log 11/12，test_unreadable_file 失败。独立复现 chmod 000 后 access(R_OK) 为假但打开读取成功。后续需核对 do_open 与 access_guest 虚拟权限判定，不能归为 GPU 性能异常。
- tests/host 六个独立源码 fixture 全部通过，包括统计、P1、消息队列限制、运行时、发送期限和 spawn_lifetime。guest10.log 在现有 575 环境跑 10 × 8，70 通过，10 次 spawn_inheritance 失败。每轮低位收到 EOF，1024、1820、2100 未收到，显式继承和 dup2 控制符合预期。parent_exit_events 10/10。新版 close_unlisted 的抽取测试通过，仍需换新版重跑 80 项次。helper-smoke.log 只验证 shell 与 sleep 退出后的观察脚本，未关闭真实 ChatGPT。
- JDK 和 Android SDK 37.0 编译 55 个 Java 测试类，49 项通过（39 常规、HostPrivilege、7 HID、GpuDriver、InstallHistory）。LogTail 遇到 android.jar Uri.Builder Stub，另 5 项 AudioEof、ExitReport、FirmwareResume、HapticTiming、InstallShare 依赖 Android 运行时。未按通过计。
- native.log 单源 C++ 33 项，18 项通过，signtest 两处只读目录断言失败，14 项依赖 Linux/Android 接口。用本机 NDK 头文件和库配合 Zig 对这 14 项及 audiolinktest 做 Android ARM64 API 33 交叉编译，cross.log 15/15 链接成功，尚未在 Android 上运行。未跑完整 scripts/test-host.sh、ABI 和设备专用测试。
- fwprep-apfs.log 用 tools/fwprep/with-apfs.sh 纳入仓库 APFS 补丁，Go 顶层 117 通过、8 失败、1 个 TestHelperDMG 跳过。失败分组如下。权限相关 TestDeviceIdentityPreservesUnreadableFile、TestSparseBundleUnreadableBand、TestDisableDaemonsPreservesExistingOnFailure、TestPrepareMacOSDataUmaskAndLaunchAgents、TestLegacyStoreMigrationRetry。硬链接或别名一致性 TestExtractWorkers、TestInstallSubcache（别名仍为旧值，需复核复制回退）。TestDMGVolumes 的 HFS+ 和 APFS 均在 hdiutil create 失败。下一步先隔离文件语义问题，保留原断言，在支持硬链接和权限的主机对照，随后才可评价候选。

### 2026-12-20 文件语义修复（本机源码验证，未部署）

- FS1 普通 macOS 数据读取复用 O_PATH 固定的 inode 权限检查，带锁打开在等待前后重查。虚拟模式下 O_RDWR 同时要求读写，O_RDONLY|O_TRUNC 要求读写，truncate 只要求写。保留 root、设备和现有 fd 行为。fs_permissions_fixture 覆盖 512 种权限、组、补充组、其他用户及 root，已通过。bsd.cpp Android ARM64 交叉编译通过。需在新版实测打开开销及只读路径，旧版 000 可读仍是对照。

- FS2 显式虚拟化目录新增写入与搜索权限检查，覆盖创建、删除、重命名两端、链接及克隆目标等。禁止创建时仍允许打开已有文件，去掉 O_CREAT 防止并发删除后意外新建。普通创建改用排他尝试确定归属。FS1 测试扩展只读目录及现有文件分支通过，bsd.cpp、bsd_fs.cpp 目标编译通过。仍需实测文件系统并发与目录移动。

- FS3 linkat 默认处理末端链接本身，识别 FOLLOW 与 NOFOLLOW_ANY，拒绝未知位。WebKit 回退加锁后复查 inode，限制计数溢出及重复发布。保留 pathtest 要求的无关目录 EACCES，未用文件复制冒充普通硬链接。Android ARM64 bsd_fs.cpp 编译与 pathtest 链接成功。新增 tests/guest/fs_semantics.py，当前旧内核复现 000 读取、只写 RDWR、只读目录三类变更及 link 共 6 处失败，见 fs-review/old-fs.log。

- FS4 fwprep 保留原生硬链接优先，替换时在目标目录私有临时目录暂存，失败保留旧目标。宿主拒绝链接时，仅安装树内不可变 dyld cache 的别名使用相对符号链接，共享安装后原位补丁，其余文件保留独立复制。TestInstallSubcache 和新增目的文件保护测试通过。umask 022 重跑 TestPrepareMacOSDataUmaskAndLaunchAgents 通过（原会话 077 影响测试准备，未改系统设置）。TestExtractWorkers 在旧客体仍无法获得原生硬链接。

- FS5 修复窄权限创建把 umask 已屏蔽的组及其他权限加回的问题。chmod/fchmod 发布虚拟权限失败时返回错误并尝试还原宿主权限。新增文件和目录在元数据写入失败时收紧权限，不按可能已被替换的名称删除。路径和描述符错误注入测试通过，3 个源文件交叉编译通过。旧内核新增复现 file/directory umask 两项，fs_semantics 合计 8 个失败，仍要用新版实测。

- FS6 在独立 fork 内以 501 身份测试实际 spawn_open、chmod 扩展属性、禁止截断、已开 fd、只读目录 O_CREAT 两条路径。含该用例的 workqtest 与最新版 ikernel 均已用 Zig + Android sysroot 交叉编译、静态链接成功，不等同官方 NDK CMake 构建或实机通过。日志在 continuation/fs-review 下。

- FS7 Host 复跑保留 host.log 原始 6 个 DNS 子测试失败。仅当建立参照链接收到 AccessDeniedException 时，DNS 测试保留打开通道防止旧 inode 重用，比对非空 fileKey，其他环境仍走 Files.isSameFile。新增相同内容替换的阴性对照，12/12 通过。此项只验证 DNS 发布，不计入内核硬链接验收。

- FS8 实机入口与复跑结果。原生 pathtest 和 workqtest 可先做 Android ARM64 API 33+ 独立测试。脚本 sh -n 通过，模拟 ADB 验证成功、失败退出码、非法路径和清理，未连接设备。实际构建含 51 个内核源单元，静态 ELF 的 SHA256 为 7f3ab5461b778956465a5beb5ea50f68800c4b63dfd24e3052474ae5ee344308。未签名、打包 APK 或部署。交接目录 continuation/fs-review/ 下保留 FS-device.tar.gz、final/ikernel 和日志。8/8 源码专项、49/49 脚本通过，host-after.log 74 个方法 73 通过，仅 Linux pidfd 跳过。Go 在 umask 022 下 120 通过、6 失败、1 跳过，剩余权限 4 项、硬链接 1 项、hdiutil 1 项；gpu-perf 11/12，000 读取仍失败。当前旧客体 10 轮 70/80，失败仍集中于 spawn_inheritance。实机需复跑 fs_semantics 和 80 项次，不可将本机源码验证视为实机通过。

### 2026-12-20 PadLab 576 实机验证（codex/helper-exit 1a2af2e0 / tree ebd1a7a3）

- 已从同一棵树构建并安装候选 576 `lab-codex-helper-exit`（SHA-256
  `ab6c16cb798886348591c3c4d0a72c30623b03b96f6679347c1fb7e6a7481a27`），
  数据 inode `1280068`/firstInstallTime 保持，官方 1154 未动。运行中
  ikernel hash = `511dedc7…`（与 build/android/ikernel 和 APK 内文件相同）。
- host 全套先因 `threadinfotest` 仍旧期望「任何容量都返回 64」失败；按 P0-3a
  新语义（<36→0；36–63→36 + KERN_RESOURCE_SHORTAGE；≥64→64）修正测试后通过
  （64 s，rc=0）。`workqtest`、`pathtest` 经同树 `FS-device` 原生入口通过；
  `fs_semantics` 的文件权限和 umask 检查通过，只有已知普通硬链接 EACCES 失败。
- `runtime_regression --rounds 10` **80/80 通过，Failures: []**。第一次 1 轮
  `spawn_inheritance` 失败是测试只 select 一次、fd 50 先 EOF 后提前返回；
  临时内核日志确认高号 fd 已关闭；修正等待逻辑后 10 轮全部通过。**高编号 fd
  继承未再观察到泄漏**。两处均只改测试（codex/device-validation 的
  d5a11172、39d41d2f），未改内核逻辑。
- **未通过项**：ChatGPT 正常退出 20 秒后仍有 3 Aperitif + 1 Renderer（PPID 1；
  先一次会话的 5 个也仍在，Activity Monitor 累计 9 个）；575 已有此问题，未修。
  当前 ikernel.log 还有 33 次同 PC `0x1858de3e4`、fault `0x410000030` 的
  Codex (Aperitif) guest signal 11；无 575 同条件日志，是否新回归未判定。
- Siri 120 s 内 runs=0/not running，无重启；chronod running/runs=1、桌面
  WidgetKit 显示正常；Safari 渲染/滚动通过，gpu-host 无 device lost/no room；
  fsync/复制/zip/SQLite/文件创建冒烟通过。未登录 ChatGPT，未测长对话/流式；
  按用户要求仅做 5 分钟轻量观测；未做 2 h 长稳、sleep/wake、内存压力、
  WidgetKit 控件或同条件 575 A/B。
- 结果与脱敏日志：`docs/handoff/device-validation-next/`（SUMMARY、BUILD_INFO、
  REGRESSION、PERFORMANCE、KNOWN_ISSUES、logs）。**候选 576 未验收为 stable。**
- 后续：用户反馈 ChatGPT 打不开；576 上 `open -a ChatGPT` 的主进程 434 在
  40 秒内仍是白底加载页，回退 575 后 15 秒内恢复原登录会话，575 当前
  `ikernel.log` 的 guest fault=0、signal 11=0。**ChatGPT 白屏已由 575/576
  对照确认为 576 回归（具体提交未二分）**；当前已回退 575，数据 inode
  1280068/官方 1154 保持。见同目录 KNOWN_ISSUES 第 2/4 节。
- **2026-12-20 15:15 修复候选 577**：同法 bisect 到首个坏提交
  `fb1ecff8`（good `88ca5b10`，bad `2cd125d3`；22 秒计数 0/0、3/6、2/4）。
  根因：`fb1ecff8` 给 `realize_remote_map` 加了 `claim_free`，但普通大
  `mmap`（`do_mmap` → `vm::allocate`）会用落在 [0x410000000,0x4f0000000)
  的 hint/搜索地址，把 remote window 的 0x410000000 先标记 used，导致
  remote mapping 拒绝安装，Helper SIGSEGV。修复 `1279ba8a`：
  `find_free_run_locked` / `do_mmap` 的普通分配避开 remote window，并加
  `vmforktest` host 回归断言。候选 **577 `lab-codex-helper-exit-fix`**，
  APK `e86734e2…`，kernel `20e54dc4…`，数据 inode 1280068/官方 1154 保持。
  实机 ChatGPT 22 秒内恢复原登录会话、kernel fault=0/0；host rc=0、
  runtime 1 轮 8/8 + 10 轮 80/80、FS-device rc=0；`fs_semantics` 仍仅已知
  link EACCES。修复源 `codex/helper-exit-fix` `1279ba8a`；验证分支
  `codex/device-validation` `6b0268a1`（fix cherry-pick `e51c9a64`），文档
  `docs/handoff/device-validation-next/FIX_577.md`。**不标 stable**；Helper
  退出残留未重测，未做长稳。
