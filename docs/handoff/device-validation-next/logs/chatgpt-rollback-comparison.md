# ChatGPT follow-up comparison (2026-12-20 14:46–14:49 CST)

## On 576, after user reported "ChatGPT 打不开"

- 14:46:37: `lsappinfo list | grep -i ChatGPT` showed only
  `"Dock Extra (ChatGPT.app)"`; no main app entry. `ps -axo` showed 5 orphan
  helpers (4 `Codex (Aperitif)` + 1 `Codex (Aperitif Renderer)`), all PPID 1.
- 14:47:05: `open -a ChatGPT` -> `lsappinfo` registered `"ChatGPT" (in front)`;
  main guest pid **434** appeared.
- The monitor kept seeing main 434 at 14:47:36. Screenshots taken about 12 s
  and 40 s after launch were both the white OpenAI splash/loading screen; no
  main UI was visible. The process did not immediately exit.
- This was after the earlier 576 run had already generated 33
  `Codex (Aperitif)` guest signal 11 entries at the same
  pc `0x1858de3e4` / fault `0x410000030`.

## Same data after rolling back to 575

- `adb install -r -d` of the 575 rollback APK succeeded; versionCode 575,
  data inode 1280068 and firstInstallTime retained; official 1154 unchanged.
- After login, 14:49:16 `lsappinfo` showed only Dock Extra and no main pid.
- 14:49:18: `open -a ChatGPT` returned 0. 14:49:19: `lsappinfo` showed ChatGPT
  in front and main guest pid **269**.
- 14:49:32 screenshot: the normal ChatGPT window and the previously logged-in
  conversation/sidebar were visible (no white splash).
- In the current 575 `ikernel.log`: `guest fault` count = 0, `signal 11` count = 0.

Conclusion: this is a 576-versus-575 behavioral regression in the same user
data and login state. The exact introducing commit was not bisected; the
remote-VM/IOKit/IPC commits after 575 are the first candidates. The device was
left on 575 so ChatGPT is usable again.
