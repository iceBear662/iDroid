# 候选版交叉构建记录

[交接首页](../../AGENT_HANDOFF.md) · [测试结果](results.md) · GitHub 版本 `c8f568a`

每行末尾的 0 是编译返回码。首次构建后更新了进程峰值路径与压力测试，最后两份记录为增量重编。未在 Android 上执行这些测试。
### stability/verification/build.log

```text
kernel/log.cpp 0
kernel/darwin.cpp 0
kernel/avc.cpp 0
kernel/cred.cpp 0
kernel/main.cpp 0
kernel/diskimage.cpp 0
kernel/vm.cpp 0
kernel/pacga.cpp 0
kernel/counter.cpp 0
kernel/commpage.cpp 0
kernel/path.cpp 0
kernel/identity.cpp 0
kernel/loader.cpp 0
kernel/device_id.cpp 0
kernel/entry.S 0
kernel/isa_compat.cpp 0
kernel/signals.cpp 0
kernel/trap.cpp 0
kernel/bsd_lock.cpp 0
kernel/bsd_aio.cpp 0
kernel/bsd_fd.cpp 0
kernel/bsd.cpp 0
kernel/bsd_sysctl.cpp 0
kernel/bsd_proc.cpp 0
kernel/bsd_if.cpp 0
kernel/bsd_fs.cpp 0
kernel/bsd_misc.cpp 0
kernel/fileport.cpp 0
kernel/bsd_net.cpp 0
kernel/codesign.cpp 0
kernel/mach.cpp 0
kernel/mig.cpp 0
kernel/ipc.cpp 0
kernel/iosurface.cpp 0
kernel/scaler.cpp 0
kernel/shm.cpp 0
kernel/sem.cpp 0
kernel/gpu.cpp 0
kernel/sandbox.cpp 0
kernel/memobj.cpp 0
kernel/proc.cpp 0
kernel/battery.cpp 0
kernel/bluetooth.cpp 0
kernel/bluetooth_audio.cpp 0
kernel/sensors.cpp 0
kernel/torch.cpp 0
kernel/wifi.cpp 0
kernel/threads.cpp 0
kernel/hostlink.cpp 0
kernel/iokit.cpp 0
kernel/kevent.cpp 0
```

### stability/verification/runners.log

```text
tests/host/msgtest.cpp 0
tests/host/psettest.cpp 0
tests/host/threadinfotest.cpp 0
tests/host/keventactivetest.cpp 0
tests/host/keventdeletetest.cpp 0
tests/host/keventidletest.cpp 0
tests/host/signalkevtest.cpp 0
tests/host/keventservicetest.cpp 0
tests/host/locktest.cpp 0
tests/host/sandboxtest.cpp 0
tests/host/socktest.cpp 0
```

### stability/verification/relink.log

```text
kernel/proc.cpp 0
```

### stability/verification/retest.log

```text
tests/host/keventactivetest.cpp 0
```
