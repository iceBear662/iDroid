# Logs

These are the sanitized logs for the PadLab 576 validation. Host-specific
absolute host paths were replaced with placeholders.
No credentials, APK files, firmware, user data, or device serial numbers are
included. Full guest `ikernel.log` stayed in the local, ignored work directory;
`helper-signal11.log` contains the relevant fault lines and one register/stack
block only.

Notes:

- `host-tests-initial.log` is the original run that failed the outdated
  `threadinfotest` capacity expectation. `host-tests-after-testfix.log` is the
  passing rerun with the validation branch's test-only change.
- `runtime-regression-1-before-testfix.log` shows the first
  `spawn_inheritance` fail. The kernel was changed only by temporary diagnostic
  builds; `runtime-regression-1-after-testfix.log` and
  `runtime-regression-10.log` are the formal 576 runs after restoring it.
- `spawn-*578*.log`, `close-high-diag.log`, and `child-fds-scan.txt` are
  diagnostics collected with temporary log-instrumented kernel builds (never
  intended as the candidate).
- `soak-5min.log` and `soak-android-5min.log` are one 5-minute light
  observation only (stopped at the user's request), not a substitute for
  2-hour soak.
- `chatgpt-rollback-comparison.md` and `chatgpt-open-probe-575.log` are the
  follow-up evidence after the user reported ChatGPT would not open on 576;
  a same-data 575 rollback restored the UI within 15 seconds.

- `fix577-*`：修复候选 577 的 host/runtime/FS-device 日志、kernel log、build state。
  根因与 bisect 记录在 `../FIX_577.md`。
