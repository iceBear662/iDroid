// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

// These standalone binaries use host pointers and do not link guest entry.S.
// Require a complete read, including for inaccessible descriptor payloads.
#include <cstdint>
#include <sys/uio.h>
#include <unistd.h>

namespace idroid {
bool guest_read(void* dst, uint64_t src, uint64_t bytes) {
  if (!bytes) return true;
  iovec local{dst, bytes}, remote{reinterpret_cast<void*>(src), bytes};
  return process_vm_readv(getpid(), &local, 1, &remote, 1, 0) == static_cast<ssize_t>(bytes);
}
bool guest_write(uint64_t dst, const void* src, uint64_t bytes) {
  if (!bytes) return true;
  iovec local{const_cast<void*>(src), bytes}, remote{reinterpret_cast<void*>(dst), bytes};
  return process_vm_writev(getpid(), &local, 1, &remote, 1, 0) == static_cast<ssize_t>(bytes);
}
}  // namespace idroid
