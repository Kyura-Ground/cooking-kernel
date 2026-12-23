"""Exercise BakaSU's inode helper with a credential-checked VFS boundary."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1]).read_text()
start = source.index('static inline void ksu_set_file_immutable(')
body = source.index('{', start)
end, depth = body + 1, 1
while depth:
    depth += (source[end] == '{') - (source[end] == '}')
    end += 1
helper = source[start:end]

prelude = r'''
#include <stdbool.h>
#include <stdio.h>
#include <errno.h>
#define KERNEL_VERSION(a,b,c) (((a) << 16) | ((b) << 8) | (c))
#define LINUX_VERSION_CODE KERNEL_VERSION(4,19,325)
#define LOOKUP_FOLLOW 1
#define S_IMMUTABLE 16
struct cred { int domain; };
struct inode { unsigned int i_flags; };
struct dentry { struct inode *d_inode; };
struct path { struct dentry *dentry; void *mnt; };
static struct cred zygote = {1}, privileged = {2};
static struct cred *ksu_cred __attribute__((unused)) = &privileged;
static const struct cred *active = &zygote;
static struct inode inode;
static struct dentry dentry = {&inode};
static int path_error, mount_error, lookups, puts_count, writes, drops, locks;
static __attribute__((unused)) const struct cred *override_creds(const struct cred *cred) {
    const struct cred *saved = active; active = cred; return saved;
}
static __attribute__((unused)) void revert_creds(const struct cred *cred) { active = cred; }
static int kern_path(const char *name, int flags, struct path *path) {
    (void)name; (void)flags; lookups++;
    if (active != &privileged) return -EACCES;
    if (path_error) return path_error;
    path->dentry = &dentry; path->mnt = &dentry;
    return 0;
}
static struct inode *d_inode(struct dentry *d) { return d->d_inode; }
static int mnt_want_write(void *mnt) { (void)mnt; writes++; return mount_error; }
static void mnt_drop_write(void *mnt) { (void)mnt; drops++; }
static void path_put(struct path *path) { (void)path; puts_count++; }
static void inode_lock(struct inode *node) { (void)node; locks++; }
static void inode_unlock(struct inode *node) { (void)node; locks--; }
'''
main = r'''
int main(void) {
    struct { const char *name; bool immutable; int initial, path_error, mount_error, expected, puts_count, writes, drops; } cases[] = {
        {"set flag", true, 0, 0, 0, S_IMMUTABLE, 1, 1, 1},
        {"clear flag", false, S_IMMUTABLE, 0, 0, 0, 1, 1, 1},
        {"lookup failure", true, 0, -ENOENT, 0, 0, 0, 0, 0},
        {"read-only mount", true, 0, 0, -EROFS, 0, 1, 1, 0},
    };
    int failures = 0;
    for (unsigned i = 0; i < sizeof(cases)/sizeof(cases[0]); i++) {
        active = &zygote; inode.i_flags = cases[i].initial;
        path_error = cases[i].path_error; mount_error = cases[i].mount_error;
        puts_count = writes = drops = locks = lookups = 0;
        ksu_set_file_immutable("/data/adb/ksud", cases[i].immutable);
        if (active != &zygote || inode.i_flags != (unsigned)cases[i].expected ||
            puts_count != cases[i].puts_count || writes != cases[i].writes ||
            drops != cases[i].drops || locks || lookups != 1) {
            printf("FAIL %s: flags=%u puts=%d writes=%d drops=%d locks=%d\n",
                   cases[i].name, inode.i_flags, puts_count, writes, drops, locks);
            failures++;
        }
    }
    printf("BakaSU file credentials: %d failures\n", failures);
    return !!failures;
}
'''
with tempfile.TemporaryDirectory(prefix='x00td-file-cred-') as directory:
    unit = Path(directory) / 'helper.c'
    binary = Path(directory) / 'helper'
    unit.write_text(prelude + helper + main)
    subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', str(unit), '-o', str(binary)], check=True)
    sys.exit(subprocess.run([str(binary)]).returncode)
