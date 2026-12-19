# 旧设备失败基线

[交接首页](../../AGENT_HANDOFF.md) · [测试结果](results.md) · GitHub 版本 `运行中旧内核，确切提交未确认`

这些是修改前设备的失败记录。异常堆栈中的本地工作区路径已改成仓库相对路径。P1 早期检查与最终六项检查有重叠，属性删除后的后续读取失败不能重复计算为独立缺陷。
### stability/verification/guest-baseline.log

```text
fd 6 retained True expected True
fd 4 retained True expected False
round=1 converted_socket status=1 elapsed=0.223s
Traceback (most recent call last):
  File "tests/guest/execsocket.py", line 15, in <module>
    assert bool(readable) != inherit, (inherit, readable)
           ^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: (False, [])
round=1 execsocket status=1 elapsed=2.184s
Traceback (most recent call last):
  File "tests/guest/port_limit.py", line 18, in <module>
    assert rc == 0x10000004, hex(rc)
           ^^^^^^^^^^^^^^^^
AssertionError: 0x0
round=1 port_limit status=1 elapsed=0.125s
empty poll wakeups in 300 ms: 183143
Traceback (most recent call last):
  File "tests/guest/kqueue_poll_idle.py", line 33, in <module>
    assert wakes == 0, "empty kqueue remained readable"
           ^^^^^^^^^^
AssertionError: empty kqueue remained readable
round=1 kqueue_poll_idle status=1 elapsed=0.378s
host_statistics 2 [0, 0, 0, 0, 0, 0]
host_statistics64 4 [16689, 153192, 144493, 149899, 0, 0]
host_statistics 1 [8, 8, 2147483648, 16777228, 2, 0]
host_statistics(3) returned 0, 2/4 words
VM flavor 2 has no page counters
load average contains ARM64 CPU type
KERN_PROC_ALL returned no data
round=1 macos_host_stats status=1 elapsed=0.075s
sandbox unresolved path errno 0 expected 62
msync 1 errno 0 expected 0
msync 16 errno 0 expected 0
msync 17 errno 0 expected 22
msync_nocancel errno 78 expected 0
fdatasync errno 78 expected 0
fdatasync invalid errno 78 expected 9
set errno 0 expected 0
get followed errno 0 expected 0
get restricted errno 0 expected 62
set restricted errno 0 expected 62
remove restricted errno 0 expected 62
get beneath errno 93 expected 45
verify unchanged errno 93 expected 0
FAILED sandbox unresolved path, msync 17, msync_nocancel, fdatasync, fdatasync invalid, get restricted, set restricted, remove restricted, get beneath, verify unchanged
round=1 p1_compat status=1 elapsed=0.125s
Failures: [(1, 'converted_socket', 1), (1, 'execsocket', 1), (1, 'port_limit', 1), (1, 'kqueue_poll_idle', 1), (1, 'macos_host_stats', 1), (1, 'p1_compat', 1)]
```

### p1-runtime/verification/guest-before.log

```text
sandbox unresolved path errno 0 expected 62
msync 1 errno 0 expected 0
msync 16 errno 0 expected 0
msync 17 errno 0 expected 22
msync_nocancel errno 78 expected 0
fdatasync errno 78 expected 0
fdatasync invalid errno 78 expected 9
set errno 0 expected 0
get followed errno 0 expected 0
get restricted errno 0 expected 62
set restricted errno 0 expected 62
remove restricted errno 0 expected 62
get beneath errno 93 expected 45
verify unchanged errno 93 expected 0
FAILED sandbox unresolved path, msync 17, msync_nocancel, fdatasync, fdatasync invalid, get restricted, set restricted, remove restricted, get beneath, verify unchanged
```
