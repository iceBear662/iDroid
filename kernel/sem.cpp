// SPDX-License-Identifier: GPL-3.0-or-later

#include "sem.h"

#include "darwin.h"
#include "shm.h"

namespace idroid::sem {

int wait(std::atomic<uint32_t>* value, bool (*interrupted)()) {
  while (true) {
    uint32_t v = value->load();
    if (v > 0) {
      if (value->compare_exchange_weak(v, v - 1)) return 0;
    } else {
      if (interrupted && interrupted()) return darwin::EINTR_;
      // shm::wait already supplies BlockingGuard. A signal can arrive
      // between the check and futex entry. Bound that race without ever
      // incrementing the token counter to signal an interruption.
      shm::wait(value, 0, interrupted ? 500000000LL : -1);
    }
  }
}

int trywait(std::atomic<uint32_t>* value) {
  uint32_t v = value->load();
  while (v > 0) {
    if (value->compare_exchange_weak(v, v - 1)) return 0;
  }
  return darwin::EAGAIN_;
}

void post(std::atomic<uint32_t>* value) {
  value->fetch_add(1);
  shm::futex_wake_one(value);
}

}  // namespace idroid::sem
