// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <atomic>
#include <stdint.h>

namespace idroid {
// Bounded observer cache. Never retain ThreadHost pointers across a /proc read.
// No polling thread, allocation or blocking if a sampler is interrupted.
struct ThreadUsage {
  std::atomic_flag busy = ATOMIC_FLAG_INIT;
  uint64_t key{}, wall{}, cpu{};
  int32_t tid{}, usage{};

  int32_t sample(uint64_t identity, int32_t host_tid, uint64_t now, uint64_t used) {
    if (busy.test_and_set(std::memory_order_acquire)) return 0;
    if (!wall || tid != host_tid || key != identity) {
      tid = host_tid;
      key = identity;
      usage = 0;
      wall = now;
      cpu = used;
    } else if (now > wall && now - wall >= 100000) {
      // Times in microseconds. A peer's jiffy counter can lag self rusage.
      uint64_t delta = used > cpu ? used - cpu : 0;
      usage = delta >= now - wall ? 1000 : static_cast<int32_t>(delta * 1000 / (now - wall));
      wall = now;
      cpu = used;
    }
    int32_t result = usage;
    busy.clear(std::memory_order_release);
    return result;
  }
};
}  // namespace idroid
