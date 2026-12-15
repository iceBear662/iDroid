// SPDX-License-Identifier: GPL-3.0-or-later

// A pipe marked close-on-exec must be closed when the guest image is replaced,
// while an ordinary pipe stays open. The guest replaces mappings in place, so
// the kernel has to close these itself instead of leaving it to execve.
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <unistd.h>

#define MAX_CHECKS 16

static int check_fds(int argc, char** argv) {
  int bad = 0;
  for (int i = 2; i < argc; ++i) {
    const int want_open = argv[i][0] == 'o';
    const int fd = atoi(argv[i] + 1);
    errno = 0;
    const int flags = fcntl(fd, F_GETFD);
    const int e = errno;
    if (want_open) {
      if (flags < 0) {
        printf("fd %d should stay open: %s\n", fd, strerror(e));
        bad = 1;
      }
    } else if (flags >= 0) {
      printf("fd %d should be closed\n", fd);
      bad = 1;
    } else if (e != EBADF) {
      printf("fd %d: %s\n", fd, strerror(e));
      bad = 1;
    }
  }
  return bad;
}

static void add_check(char specs[][20], const char** args, int* n, char want, int fd) {
  snprintf(specs[*n], 20, "%c%d", want, fd);
  args[*n + 2] = specs[*n];
  ++*n;
}

static int wait_ok(pid_t pid) {
  int status = 0;
  const pid_t w = waitpid(pid, &status, 0);
  if (w == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0) return 1;
  printf("child wait: %s status %#x\n", w == pid ? "reaped" : "lost", status);
  return 0;
}

static int exec_checks(const char* self) {
  int keep[2], close_pair[2], one[2], cleared[2], dup_pipe[2], ioctl_pipe[2], dup3_pipe[2];
  if (pipe(keep) || pipe2(close_pair, O_CLOEXEC) || pipe(one) ||
      fcntl(one[1], F_SETFD, FD_CLOEXEC) < 0 || pipe2(cleared, O_CLOEXEC) ||
      fcntl(cleared[0], F_SETFD, 0) < 0 || fcntl(cleared[1], F_SETFD, 0) < 0 ||
      pipe(dup_pipe) || pipe(ioctl_pipe) || ioctl(ioctl_pipe[0], FIOCLEX) < 0 ||
      pipe(dup3_pipe)) {
    perror("setup");
    return 1;
  }
  const int dupfd = fcntl(dup_pipe[1], F_DUPFD_CLOEXEC, 64);
  if (dupfd < 0) {
    perror("F_DUPFD_CLOEXEC");
    return 1;
  }
  const int dup3fd = dup3(dup3_pipe[1], 100, O_CLOEXEC);
  if (dup3fd < 0) {
    perror("dup3");
    return 1;
  }

  char specs[MAX_CHECKS][20];
  const char* args[MAX_CHECKS + 3];
  int n = 0;
  args[0] = self;
  args[1] = "check";
  add_check(specs, args, &n, 'o', keep[0]);
  add_check(specs, args, &n, 'o', keep[1]);
  add_check(specs, args, &n, 'c', close_pair[0]);
  add_check(specs, args, &n, 'c', close_pair[1]);
  add_check(specs, args, &n, 'o', one[0]);
  add_check(specs, args, &n, 'c', one[1]);
  add_check(specs, args, &n, 'o', cleared[0]);
  add_check(specs, args, &n, 'o', cleared[1]);
  add_check(specs, args, &n, 'o', dup_pipe[0]);
  add_check(specs, args, &n, 'o', dup_pipe[1]);
  add_check(specs, args, &n, 'c', dupfd);
  add_check(specs, args, &n, 'c', ioctl_pipe[0]);
  add_check(specs, args, &n, 'o', ioctl_pipe[1]);
  add_check(specs, args, &n, 'o', dup3_pipe[0]);
  add_check(specs, args, &n, 'o', dup3_pipe[1]);
  add_check(specs, args, &n, 'c', dup3fd);
  args[n + 2] = NULL;

  fflush(stdout);
  const pid_t pid = fork();
  if (pid == 0) {
    execv(self, (char* const*)args);
    _exit(127);
  }
  if (pid < 0) {
    perror("fork");
    return 1;
  }
  int bad = !wait_ok(pid);
  printf("exec close-on-exec pipes: %s\n", bad ? "failed" : "ok");
  return bad;
}

int main(int argc, char** argv) {
  setvbuf(stdout, NULL, _IONBF, 0);
  if (argc > 1 && !strcmp(argv[1], "check")) return check_fds(argc, argv);

  int bad = exec_checks(argv[0]);
  printf(bad ? "FAILED\n" : "done\n");
  return bad != 0;
}
