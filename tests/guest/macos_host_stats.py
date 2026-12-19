# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only smoke test under the macOS guest. Requires Python 3."""
import ctypes as c
import time

lib = c.CDLL(None)
host = lib.mach_host_self()


def sample(name, flavor, cap):
    words = (c.c_uint * cap)()
    count = c.c_uint(cap)
    result = getattr(lib, name)(host, flavor, words, c.byref(count))
    if result or count.value != cap:
        raise RuntimeError(f"{name}({flavor}) returned {result}, {count.value}/{cap} words")
    return list(words)


def main():
    failed = []
    samples = {}
    for name, flavor, cap in [('host_statistics', 3, 4), ('host_statistics', 2, 15),
                              ('host_statistics64', 4, 38), ('host_statistics', 1, 6)]:
        try:
            samples[flavor] = sample(name, flavor, cap)
            print(name, flavor, samples[flavor][:6])
        except RuntimeError as error:
            failed.append(str(error))
    for flavor in (2, 4):
        if flavor in samples and not any(samples[flavor][:4]):
            failed.append(f'VM flavor {flavor} has no page counters')
    if 1 in samples and samples[1][3] == 0x0100000C:
        failed.append('load average contains ARM64 CPU type')
    if 3 in samples:
        time.sleep(1)
        delta = [(b-a) & 0xffffffff for a, b in
                 zip(samples[3], sample('host_statistics', 3, 4))]
        print('CPU tick deltas', delta)
        if not sum(delta):
            failed.append('CPU counters did not advance')
    mib = (c.c_int * 3)(1, 14, 0)
    size = c.c_size_t()
    if lib.sysctl(mib, 3, None, c.byref(size), None, 0) or not size.value:
        failed.append('KERN_PROC_ALL returned no data')
    else:
        data = c.create_string_buffer(size.value)
        if lib.sysctl(mib, 3, data, c.byref(size), None, 0) or not size.value or size.value % 648:
            failed.append('invalid kinfo_proc reply')
        else:
            print('processes', size.value // 648)
    if failed:
        raise SystemExit('\n'.join(failed))


if __name__ == '__main__':
    main()
