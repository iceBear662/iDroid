// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/xattr.h>

#include "darwin.h"
#include "path.h"
#include "proc.h"

namespace idroid::trap {

// A chmod'd directory keeps 0700 on Android so other guest identities can
// still use it. Enforce its explicit guest write AND search bits for changes
// to entries. Leave unvirtualized directories to the existing host policies.
inline int parent_denied(const char* name) {
  const auto& cr = proc::cred();
  if (!darwin::g_macos_ssv || !cr.euid) return 0;
  const char* slash = strrchr(name, '/');
  if (!slash || slash == name) return 0;
  char parent[path::kMax];
  size_t len = slash - name;
  if (len >= sizeof parent) return ENAMETOOLONG;
  memcpy(parent, name, len);
  parent[len] = 0;
  uint16_t mode;
  ssize_t n = getxattr(parent, darwin::kModeAttr, &mode, sizeof mode);
  if (n < 0) return errno == ENODATA || errno == ENOTSUP ? 0 : errno;
  if (n != sizeof mode) return EIO;
  struct stat st;
  if (stat(parent, &st)) return errno;
  if (!S_ISDIR(st.st_mode)) return ENOTDIR;
  darwin::apply_guest_mode(st, parent, -1, true, true, false);
  int shift = st.st_uid == cr.euid ? 6 :
              st.st_gid == cr.egid || proc::has_supplementary(st.st_gid) ? 3 : 0;
  return ((mode >> shift) & 3) == 3 ? 0 : EACCES;
}

// O_CREAT may still open an existing file in a read-only directory. Remove
// creation rights before the lookup can race with unlink.
inline int restrict_creation(const char* name, int& flags) {
  if (!(flags & O_CREAT)) return 0;
  int error = parent_denied(name);
  if (!error) return 0;
  if (error != EACCES) return error;
  struct stat st;
  if (lstat(name, &st)) return errno == ENOENT ? EACCES : errno;
  if (flags & O_EXCL) return EEXIST;
  flags &= ~O_CREAT;
  return 0;
}
}  // namespace idroid::trap
