// SPDX-License-Identifier: GPL-3.0-or-later

// proc_terminate(): launchd ends a job through proc_info(PROC_INFO_CALL_TERMINATE), which
// must send its chosen signal and return that signal. The child must end by that signal and
// terminating oneself must fail with EPERM.
#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>

extern int __proc_info(int callnum, int pid, uint32_t flavor, uint64_t arg, void* buffer, int buffersize);

int main(void) {
  int bad = 0;
  pid_t child = fork();
  if (child == 0) {
    for (;;) pause();
  }
  if (child < 0) {
    printf("fork failed\nFAILED\n");
    return 0;
  }
  usleep(200 * 1000);

  errno = 0;
  int sig = __proc_info(7, child, 0, 0, NULL, 0);
  printf("proc_info terminate: %d (errno %d)\n", sig, errno);
  if (sig != SIGKILL && sig != SIGTERM) {
    bad = 1;
    kill(child, SIGKILL);
  }

  int st = 0;
  int reaped = 0;
  for (int i = 0; i < 100; ++i) {
    if (waitpid(child, &st, WNOHANG) == child) {
      reaped = 1;
      break;
    }
    usleep(50 * 1000);
  }
  if (!reaped) {
    bad = 1;
    kill(child, SIGKILL);
    waitpid(child, &st, 0);
  } else if (sig == SIGKILL || sig == SIGTERM) {
    printf("child: %s, signal %d\n", WIFSIGNALED(st) ? "signaled" : "exited",
           WIFSIGNALED(st) ? WTERMSIG(st) : 0);
    bad |= !(WIFSIGNALED(st) && WTERMSIG(st) == sig);
  }

  errno = 0;
  int self = __proc_info(7, getpid(), 0, 0, NULL, 0);
  printf("terminate self: %d (errno %d)\n", self, errno);
  bad |= !(self == -1 && errno == EPERM);
  printf(bad ? "FAILED\n" : "done\n");
  return 0;
}
