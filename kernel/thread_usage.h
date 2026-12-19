// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <atomic>
#include <stdint.h>

namespace idroid {
// Bounded observer cache. Never retain ThreadHost pointers across a /proc read.
// No polling thread, allocation or blocking if a sampler is interrupted.
struct ThreadUsage {
  uint64_t key{}, wall{}, cpu{};
  int32_t tid{}, usage{};

  int32_t sample(uint64_t identity, int32_t host_tid, uint64_t now, uint64_t used) {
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
    return usage;
  }
};

// Four entries share one nonblocking lock. Mix upper tid bits and retain
// recently sampled peers even if they map to the same bucket.
struct UsageBucket {
  std::atomic_flag busy = ATOMIC_FLAG_INIT;
  ThreadUsage entries[4]{};

  int32_t sample(uint64_t key, int32_t tid, uint64_t now, uint64_t used) {
    if (busy.test_and_set(std::memory_order_acquire)) return 0;
    ThreadUsage* slot = entries;
    for (auto& e : entries) {
      if (e.wall && e.tid == tid && e.key == key) { slot = &e; break; }
      if (e.wall < slot->wall) slot = &e;
    }
    int32_t result = slot->sample(key, tid, now, used);
    busy.clear(std::memory_order_release);
    return result;
  }

  void after_fork() {
    for (auto& e : entries) {
      if (e.wall) e.wall = 0;
    }
    if (busy.test(std::memory_order_relaxed)) busy.clear(std::memory_order_relaxed);
  }
};
inline uint32_t usage_bucket(uint32_t tid) { return (tid ^ (tid >> 10)) & 1023u; }
}  // namespace idroid
