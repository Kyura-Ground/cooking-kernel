"""Exercise the kernel's suspend-time sysfs formatter as a userspace unit."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def function(source, name):
    declaration = re.search(
        r"^[A-Za-z_][\w \t*]*\b" + re.escape(name) + r"\s*\([^;{}]*\)\s*\{",
        source, re.MULTILINE,
    )
    if declaration is None:
        raise ValueError("Function definition not found: " + name)
    start = declaration.start()
    body = declaration.end() - 1
    end, depth = body + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


root = Path(sys.argv[1])
reason = (root / "kernel/power/wakeup_reason.c").read_text()
time = (root / "kernel/time/time.c").read_text()
time64 = (root / "include/linux/time64.h").read_text()
unit = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
typedef int64_t s64;
typedef int32_t s32;
typedef int64_t time64_t;
typedef int64_t ktime_t;
#define NSEC_PER_SEC 1000000000LL
#define unlikely(x) (x)
#define ktime_sub(a, b) ((a) - (b))
#define ktime_to_timespec64(x) ns_to_timespec64(x)
struct timespec64 { time64_t tv_sec; long tv_nsec; };
struct kobject { int unused; };
struct kobj_attribute { int unused; };
static ktime_t curr_stime, last_stime, curr_monotime, last_monotime;
static s64 div_s64_rem(s64 value, s32 divisor, s32 *remainder) {
    *remainder = value % divisor;
    return value / divisor;
}
'''
unit += function(time, "set_normalized_timespec64") + "\n"
unit += function(time, "ns_to_timespec64") + "\n"
unit += function(time64, "timespec64_sub") + "\n"
unit += function(reason, "last_suspend_time_show") + "\n"
unit += r'''
int main(void) {
    struct {
        const char *name;
        s64 total, overhead;
        const char *want;
    } cases[] = {
        {"normal sleep", 2500000000LL, 250000000LL,
         "0.250000000 2.250000000\n"},
        {"zero sleep", 500000000LL, 500000000LL,
         "0.500000000 0.000000000\n"},
        {"negative subsecond sleep", 199999999LL, 200000000LL,
         "0.200000000 0.000000000\n"},
        {"negative multi-second sleep", 100000000LL, 2200000000LL,
         "2.200000000 0.000000000\n"},
        {"negative overhead", 500000000LL, -1LL,
         "0.000000000 0.500000001\n"},
        {"zero before first suspend", 0, 0,
         "0.000000000 0.000000000\n"},
        {"positive nanosecond preserved", 200000001LL, 200000000LL,
         "0.200000000 0.000000001\n"},
    };
    int failures = 0;
    for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        char buf[128];
        last_stime = last_monotime = 10000000000LL;
        curr_stime = last_stime + cases[i].total;
        curr_monotime = last_monotime + cases[i].overhead;
        ssize_t count = last_suspend_time_show(NULL, NULL, buf);
        if (strcmp(buf, cases[i].want) || count != (ssize_t)strlen(buf)) {
            printf("FAIL %s: got %s", cases[i].name, buf);
            failures++;
        }
    }
    printf("wakeup_reason: %d failures across %zu cases\n", failures,
           sizeof(cases) / sizeof(cases[0]));
    return !!failures;
}
'''
with tempfile.TemporaryDirectory(prefix="x00td-wakeup-time-") as directory:
    source = Path(directory) / "wakeup.c"
    binary = Path(directory) / "wakeup"
    source.write_text(unit)
    subprocess.run(
        ["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
         "-Wno-unused-parameter", str(source), "-o", str(binary)],
        check=True,
    )
    sys.exit(subprocess.run([str(binary)]).returncode)
