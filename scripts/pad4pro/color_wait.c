// SPDX-License-Identifier: GPL-3.0-or-later
// Guest-only test for upstream #1164. Report elapsed time, never the answer.
#include <CoreFoundation/CoreFoundation.h>
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

typedef CFTypeRef (*Answer)(CFStringRef);
int main(int argc, char **argv) {
    if (argc != 2 || (strcmp(argv[1],"enclosure") && strcmp(argv[1],"color"))) return 2;
    CFStringRef key = !strcmp(argv[1],"color") ? CFSTR("DeviceColor") : CFSTR("DeviceEnclosureColor");
    void *lib = dlopen("/usr/lib/libMobileGestalt.dylib", RTLD_NOW | RTLD_LOCAL);
    if (!lib) { fprintf(stderr,"MobileGestalt unavailable\n"); return 3; }
    Answer answer = (Answer)dlsym(lib,"MGCopyAnswer");
    if (!answer) { fprintf(stderr,"MGCopyAnswer unavailable\n"); return 4; }
    int status = 0;
    for (int n = 0; n < 2; ++n) {
        uint64_t start = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
        CFTypeRef value = answer(key);
        uint64_t end = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
        if (end < start || !start) return 5;
        printf("PadLab %s pass=%d value_present=%d elapsed_ms=%.3f\n",
               argv[1],n+1,value != NULL,(end-start)/1e6);
        fflush(stdout);
        if (value) CFRelease(value);
        else status = 6;
    }
    dlclose(lib);
    return status;
}
