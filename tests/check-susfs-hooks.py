"""Check the SUSFS inline call sites and their pinned BakaSU providers."""
from pathlib import Path
import sys

kernel = Path(sys.argv[1])
bakasu = Path(sys.argv[2])


def source(path):
    return (kernel / path).read_text()


required = {
    'fs/exec.c': (
        'ksu_handle_execveat(',
        'ksu_handle_execveat_sucompat(',
        'filename && !susfs_is_current_proc_no_su()',
    ),
    'fs/open.c': ('ksu_handle_faccessat(&dfd, &fname, &mode, NULL)',),
    'fs/read_write.c': ('ksu_handle_sys_read(fd, &buf, &count)',),
    'fs/stat.c': (
        'ksu_handle_stat(&dfd, &fname, &flags)',
        'ksu_handle_vfs_fstat(fd, &stat->size)',
    ),
    'fs/namei.c': ('\nint filename_lookup(',),
    'drivers/input/input.c': (
        'ksu_handle_input_handle_event(&type, &code, &value)',
    ),
    'security/security.c': ('security_add_hooks',),
    'security/selinux/hooks.c': (
        'if (rc == 0 && ksu_sid && new_tsec->sid == ksu_sid)',
        'security_secctx_to_secid("u:r:ksu:s0",',
    ),
    'security/selinux/ss/services.c': ('struct selinux_state',),
    'kernel/reboot.c': (
        'ksu_handle_sys_reboot(magic1, magic2, cmd, &arg)',
    ),
    'kernel/sys.c': ('ksu_handle_setresuid(ruid, euid, suid)',),
}
for path, needles in required.items():
    content = source(path)
    for needle in needles:
        assert needle in content, (path, needle)
    print(f'SUSFS source verified {path}')

execve = source('fs/exec.c').split('static int __do_execve_file', 1)[1]
execve = execve.split('\nstatic int do_execveat_common', 1)[0]
assert execve.count('(void)ksu_handle_post_execveat_sucompat(') == 2
success = execve.split('/* execve succeeded */', 1)[1].split('\nout:', 1)[0]
failure = execve.split('\nout_ret:', 1)[1]
for flow in (success, failure):
    assert flow.index('ksu_handle_post_execveat_sucompat') < flow.index('putname(filename)')

providers = {
    'selinux/selinux.h': ('#define KERNEL_SU_DOMAIN "ksu"',),
    'runtime/ksud_integration.c': (
        'int ksu_handle_sys_read(unsigned int fd, char __user **buf_ptr, size_t *count_ptr)',
        'void ksu_handle_vfs_fstat(int fd, loff_t *kstat_size_ptr)',
        'DEFINE_STATIC_KEY_TRUE(ksu_is_init_rc_hook_enabled)',
        'DEFINE_STATIC_KEY_TRUE(ksu_is_input_hook_enabled)',
    ),
    'feature/sucompat.c': (
        'int ksu_handle_execveat(int *fd, struct filename **filename_ptr,',
        'int ksu_handle_post_execveat_sucompat(int *fd, struct filename **filename_ptr,',
        'int ksu_handle_faccessat(int *dfd, struct filename **filename,',
        'int ksu_handle_stat(int *dfd, struct filename **filename,',
    ),
    'supercall/supercall.c': (
        'int ksu_handle_sys_reboot(int magic1, int magic2, unsigned int cmd, void __user **arg)',
    ),
    'hook/setuid_hook.c': (
        'int ksu_handle_setresuid(uid_t ruid, uid_t euid, uid_t suid)',
    ),
}
for path, needles in providers.items():
    content = (bakasu / path).read_text()
    for needle in needles:
        assert needle in content, (path, needle)

kconfig = (bakasu / 'Kconfig').read_text()
known = {line.split()[1] for line in kconfig.splitlines() if line.startswith('config ')}
fragment = source('arch/arm64/configs/vendor/extra/ksu.config')
requested = {
    line.split('CONFIG_', 1)[1].split('=', 1)[0].split()[0]
    for line in fragment.splitlines() if 'CONFIG_' in line
}
assert requested and requested <= known, requested - known
assert 'CONFIG_KSU_SUSFS=y' in fragment
for method in ('KSU_MANUAL_HOOK', 'KSU_TRACEPOINT_HOOK'):
    assert f'# CONFIG_{method} is not set' in fragment
for path in required:
    if path not in ('security/security.c', 'security/selinux/ss/services.c', 'fs/namei.c'):
        assert 'CONFIG_KSU_MANUAL_HOOK' not in source(path), path
assert '#define SUSFS_VERSION "v2.4.0"' in source('include/linux/susfs.h')
print('SUSFS v2.4.0 hooks, provider signatures and Kconfig verified')
