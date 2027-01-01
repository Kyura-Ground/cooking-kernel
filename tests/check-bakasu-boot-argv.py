"""Test the actual BakaSU argv checker with simulated usercopy faults.

This userspace harness does not replace kernel boot validation.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1]).read_text()


def function(name):
    start = source.index(name)
    start = source.rfind('\n', 0, start) + 1
    body = source.index('{', start)
    depth = 1
    end = body + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


helper = function('copy_boot_string(') if 'copy_boot_string(' in source else ''
checker = function('check_argv(')
prelude = r'''
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#define __user
#define MAX_ARG_STRINGS 0x7fffffff
#define IS_ERR(p) false
#define pr_err(...) ((void)0)
struct user_arg_ptr { const char *items[3]; int argc; };
static bool cold_page, invalid_page;
static int faultable_calls;
static int count(struct user_arg_ptr a, int max) { (void)max; return a.argc; }
static const char *get_user_arg_ptr(struct user_arg_ptr a, int i) { return a.items[i]; }
static long copy_string(char *dst, const char *src, long n) {
    if (invalid_page) return -EFAULT;
    size_t len = strnlen(src, n);
    memcpy(dst, src, len);
    if (len < (size_t)n) dst[len] = 0;
    return (long)len;
}
static __attribute__((unused)) long strncpy_from_user(char *dst, const char *src, long n) {
    faultable_calls++; return copy_string(dst, src, n);
}
static __attribute__((unused)) long ksu_strncpy_from_user_nofault(char *dst, const char *src, long n) {
    if (n <= 0) return 0;
    if (cold_page) return -EFAULT;
    long ret = copy_string(dst, src, n);
    if (ret >= n) { dst[n - 1] = 0; return n; }
    return ret >= 0 ? ret + 1 : ret;
}
'''
main = r'''
int main(void) {
    struct { const char *name, *value; int argc; bool cold, invalid, expected; } cases[] = {
        {"resident second_stage", "second_stage", 2, false, false, true},
        {"cold second_stage", "second_stage", 2, true, false,
#if defined(CONFIG_KSU_MANUAL_HOOK) || defined(CONFIG_KSU_SUSFS)
         true
#else
         false
#endif
        },
        {"different argument", "selinux_setup", 2, false, false, false},
        {"truncated argument", "second_stage_extra_long", 2, false, false, false},
        {"missing argument", "second_stage", 1, false, false, false},
        {"null argument", NULL, 2, false, false, false},
        {"invalid user page", "second_stage", 2, false, true, false},
    };
    int failed = 0;
    for (unsigned i = 0; i < sizeof(cases)/sizeof(cases[0]); i++) {
        struct user_arg_ptr argv = {{"/system/bin/init", cases[i].value, NULL}, cases[i].argc};
        char buf[16]; cold_page = cases[i].cold; invalid_page = cases[i].invalid;
        bool actual = check_argv(argv, 1, "second_stage", buf, sizeof(buf));
        if (actual != cases[i].expected) {
            printf("FAIL: %s (expected %d, got %d)\n", cases[i].name, cases[i].expected, actual);
            failed++;
        }
    }
#if !defined(CONFIG_KSU_MANUAL_HOOK) && !defined(CONFIG_KSU_SUSFS)
    if (faultable_calls) { puts("FAIL: tracepoint used faultable copy"); failed++; }
#endif
    cold_page = false; invalid_page = false;
#ifdef HAVE_COPY_BOOT_STRING
    char env[4] = {1, 1, 1, 1};
    long copied = copy_boot_string(env, "long-environment-value", sizeof(env));
    if (copied < 0 || env[3] != 0) { puts("FAIL: truncated environment is not terminated"); failed++; }
    char sentinel = 42;
    if (copy_boot_string(&sentinel, "value", 0) != 0 || sentinel != 42) {
        puts("FAIL: zero-length copy writes output"); failed++;
    }
#endif
    printf("%s: %d failures\n",
#ifdef CONFIG_KSU_MANUAL_HOOK
           "manual",
#elif defined(CONFIG_KSU_SUSFS)
           "susfs",
#else
           "tracepoint",
#endif
           failed);
    return !!failed;
}
'''
failed = False
with tempfile.TemporaryDirectory(prefix='x00td-boot-argv-') as d:
    p = Path(d)
    (p/'probe.c').write_text(prelude + '\n' + helper + '\n' + checker + '\n' + main)
    for mode in ('MANUAL_HOOK', 'SUSFS', 'TRACEPOINT_HOOK'):
        subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                        *(['-DHAVE_COPY_BOOT_STRING=1'] if helper else []),
                        '-DCONFIG_KSU_' + mode + '=1', str(p/'probe.c'),
                        '-o', str(p/'probe')], check=True)
        result = subprocess.run([str(p/'probe')], check=False)
        failed |= bool(result.returncode)
sys.exit(failed)
