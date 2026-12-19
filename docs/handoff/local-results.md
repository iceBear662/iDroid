# 源码隔离测试输出

[交接首页](../../AGENT_HANDOFF.md) · [测试结果](results.md) · GitHub 版本 `c8f568a`

以下保留各阶段输出，日志标题为历史归档标识。before.log 和 checkout.log 首行分别对应模拟调度交接的修改前后。native.log 与 checkout.log 有重复执行。
### p0-runtime/artifacts/native.log

```text
PASS socket EOF, pipe, fd reuse, inheritance, CPU sampling, VM accounting
PASS qlimit, full, send-once, timeout selection, increase, invalid rights
statistics fixtures passed
PASS 10000 rounds, 10000 writes, 10000 drains, zero stale or missed readiness checks
```

### p1-runtime/verification/native.log

```text
PASS pressure transitions, xattr lookup, sandbox path errors, sync dispatch
PASS socket EOF, pipe, fd reuse, inheritance, CPU sampling, VM accounting
statistics fixtures passed
PASS qlimit, full, send-once, timeout selection, increase, invalid rights
PASS 10000 rounds, 10000 writes, 10000 drains, zero stale or missed readiness checks
```

### p1-runtime/verification/pressure-publish.log

```text
PASS pressure transitions, xattr lookup, sandbox path errors, sync dispatch
```

### stability/verification/before.log

```text
40 ms budget, 15 ms handoff: elapsed=55 ms
```

### stability/verification/checkout.log

```text
40 ms budget, 15 ms handoff: elapsed=40 ms
PASS deadline, pre-sleep signal, interruption, wake and cleanup
PASS socket conversion, 6000 CPU samples, fork reset, socket EOF, pipe, fd reuse, inheritance, CPU sampling, VM accounting
PASS 40000 concurrent peak updates, recovery-before-scan, lifetime peak, PID reuse, pressure transitions, xattr lookup, sandbox path errors, sync dispatch
statistics fixtures passed
PASS qlimit, full, send-once, timeout selection, increase, invalid rights
```

### stability/verification/native.log

```text
40 ms budget, 15 ms handoff: elapsed=40 ms
PASS deadline, pre-sleep signal, interruption, wake and cleanup
PASS socket conversion, 6000 CPU samples, fork reset, socket EOF, pipe, fd reuse, inheritance, CPU sampling, VM accounting
PASS recovery-before-scan, lifetime peak, PID reuse, pressure transitions, xattr lookup, sandbox path errors, sync dispatch
statistics fixtures passed
PASS qlimit, full, send-once, timeout selection, increase, invalid rights
PASS 10000 rounds, 10000 writes, 10000 drains, zero stale or missed readiness checks
```

### stability/verification/concurrent.log

```text
PASS 40000 concurrent peak updates, recovery-before-scan, lifetime peak, PID reuse, pressure transitions, xattr lookup, sandbox path errors, sync dispatch
```

### stability/verification/sandbox.log

```text
ok   explicit Mac entry locks profile cache
ok   unrelated agent keeps cache access
ok   iOS unaffected
ok   inherited restriction retained
ok   profile cache root
ok   profile cache child
ok   unrelated cache
ok   outside user cache
ok   sibling after normalization
ok   RFC 4231 TC1
ok   RFC 4231 TC2
ok   RFC 4231 TC6
ok   issue generic token
ok   verify generic token with NUL len
ok   verify generic token without NUL len
ok   reject generic token under wrong boot key
ok   reject single-char tamper at every offset
ok   reject unsigned legacy zero-MAC token
ok   issue PID-targeted token
ok   accept PID-targeted token for matching PID
ok   reject PID-targeted token for wrong PID
ok   issue -1 untargeted token
ok   accept -1 untargeted token for any PID
ok   reject interior NUL smuggling
ok   reject semicolon in ext_class
ok   normalize /var -> /private/var
ok   normalize /tmp -> /private/tmp
ok   normalize root /.. clamps at /
ok   normalize rejects relative path
ok   path_within exact
ok   path_within child
ok   path_within rejects sibling prefix collision
ok   path_within trailing slash
ok   extract iOS app container
ok   extract macOS app container
ok   parent Application dir is not an app container
ok   parent macOS Containers dir is not an app container
ok   AppGroup is not an app Data container
ok   PluginKitPlugin is not an app Data container
ok   classify read-only extension
ok   classify read-write extension
ok   classify user-selected read-only
ok   classify container extension
ok   classify mach extension as non-file
ok   classify non-path subject as non-file
ok   own container read allowed
ok   own container via /var allowed
ok   parent Application dir stat allowed
ok   AppGroup allowed
ok   System path allowed
ok   other app container read denied
ok   other app container write denied
ok   other app container root denied
ok   sibling prefix collision UUID-A2 denied
ok   dot-dot traversal into UUID-B denied
ok   Keychains dir denied
ok   Keychains via /var denied
ok   keybags denied
ok   root allowed other container
ok   root allowed Keychains
ok   uncontainerized daemon allowed other container
ok   bypass-entitled app allowed other container
ok   consume read-only extension
ok   RO extension allows read inside subtree
ok   RO extension still denies write inside subtree
ok   RO extension does not leak to sibling prefix Shared2
ok   RO extension does not leak to rest of UUID-B
ok   release RO extension
ok   double-release returns false
ok   release invalid handle 0 returns false
ok   after release read is denied again
ok   RW extension allows read
ok   RW extension allows write
ok   release RW extension
ok   macOS own container metadata allowed
ok   macOS own container Data allowed
ok   macOS other container denied
ok   macOS sibling prefix collision denied
ok   macOS user Library/Keychains allowed
ok   macOS shared WidgetKit Chrono snapshot read allowed
ok   macOS shared WidgetKit Chrono snapshot write denied
ok   macOS Chrono lookalike still denied
ok   macOS shared wallpaper cache read allowed
ok   macOS shared wallpaper cache write denied
ok   macOS wallpaper cache lookalike still denied
ok   macOS unrelated cache in wallpaper agent still denied
ok   fill ExtensionTable to capacity
ok   overflow ExtensionTable returns -1
ok   release frees slot for reuse
ok   clear empties ExtensionTable
ok   clear on empty ExtensionTable remains empty
ok   re-add after clear succeeds
ok   selective clear revokes active entry
ok   root may manage containers
ok   container-manager entitlement may manage containers
ok   uncontainerized secinitd may manage containers
ok   uncontainerized containermanagerd may manage containers
ok   uncontainerized containermanagerd_system may manage containers
ok   arbitrary uncontainerized non-root denied
ok   containerized non-root app denied
ok   containerized app claiming secinitd path still denied
done
```

### stability/verification/widgets.log

```text
=== RUN   TestControlWidgetIntentDaemons
--- PASS: TestControlWidgetIntentDaemons (0.00s)
=== RUN   TestRefreshMacLaunchdPrunesOnce
=== RUN   TestRefreshMacLaunchdPrunesOnce/mac-7
=== RUN   TestRefreshMacLaunchdPrunesOnce/mac-8
=== RUN   TestRefreshMacLaunchdPrunesOnce/mac-9
--- PASS: TestRefreshMacLaunchdPrunesOnce (0.05s)
    --- PASS: TestRefreshMacLaunchdPrunesOnce/mac-7 (0.02s)
    --- PASS: TestRefreshMacLaunchdPrunesOnce/mac-8 (0.02s)
    --- PASS: TestRefreshMacLaunchdPrunesOnce/mac-9 (0.01s)
=== RUN   TestRefreshMacLaunchdRestoresChronodFromOrig
--- PASS: TestRefreshMacLaunchdRestoresChronodFromOrig (0.00s)
=== RUN   TestRefreshMacLaunchdRestoresMenuBarAgent
--- PASS: TestRefreshMacLaunchdRestoresMenuBarAgent (0.00s)
=== RUN   TestMacSettingsServicesStayOnDemand
--- PASS: TestMacSettingsServicesStayOnDemand (0.01s)
=== RUN   TestRefreshMacLaunchdEnablesMacWifiStack
--- PASS: TestRefreshMacLaunchdEnablesMacWifiStack (0.01s)
=== RUN   TestRefreshMacLaunchdRestoresStatusKitAgent
--- PASS: TestRefreshMacLaunchdRestoresStatusKitAgent (0.00s)
PASS
ok  	idroid/tools/fwprep	0.139s
```
