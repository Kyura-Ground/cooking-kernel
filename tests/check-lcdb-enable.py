"""Exercise the real LCDB enable function with a simulated status register."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile


source = (Path(sys.argv[1]) /
          "drivers/regulator/qpnp-lcdb-regulator.c").read_text()
start = source.index("static int qpnp_lcdb_enable(struct qpnp_lcdb *lcdb)")
body = source.index("{", start)
end, depth = body + 1, 1
while depth:
    depth += (source[end] == "{") - (source[end] == "}")
    end += 1

unit = r'''
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
typedef uint8_t u8;
#define BIT(n) (1U << (n))
#define pr_err(...) ((void)0)
#define pr_debug(...) ((void)0)
enum lcdb_module { LDO, NCP, BST, LDO_NCP };
struct rail { int voltage_mv, soft_start_us, vreg_ok_dbc_us; };
struct qpnp_lcdb {
    bool lcdb_enabled, lcdb_sc_disable, ttw_enable, voltage_step_ramp;
    unsigned base;
    struct rail bst, ldo, ncp;
};
static int reads, sleeps, ready_at, error_at;
static int qpnp_lcdb_ttw_exit(struct qpnp_lcdb *lcdb) { return 0; }
static int qpnp_lcdb_enable_wa(struct qpnp_lcdb *lcdb) { return 0; }
static int qpnp_lcdb_set_voltage(struct qpnp_lcdb *lcdb, int mv, u8 type)
{ return 0; }
static int qpnp_lcdb_set_voltage_step(struct qpnp_lcdb *lcdb, int mv, u8 type)
{ return 0; }
static void dump_status_registers(struct qpnp_lcdb *lcdb) {}
static void usleep_range(unsigned minimum, unsigned maximum) { sleeps++; }
'''
for name in [
    "VOLTAGE_START_MV", "VOLTAGE_STEP_MV", "MODULE_EN_BIT",
    "LCDB_ENABLE_CTL1_REG", "INT_RT_STATUS_REG", "VREG_OK_RT_STS_BIT",
]:
    unit += re.search(r"^#define[ \t]+" + name + r"[ \t]+[^\n]+",
                      source, re.MULTILINE)[0] + "\n"
unit += r'''
static int qpnp_lcdb_write(struct qpnp_lcdb *lcdb, unsigned addr,
                           u8 *value, int length)
{
    if (addr != lcdb->base + LCDB_ENABLE_CTL1_REG ||
        length != 1 || *value != MODULE_EN_BIT)
        abort();
    return 0;
}
static int qpnp_lcdb_read(struct qpnp_lcdb *lcdb, unsigned addr,
                          u8 *value, int length)
{
    if (addr != lcdb->base + INT_RT_STATUS_REG || length != 1 ||
        ++reads > 10)
        abort();
    if (reads == error_at)
        return -EIO;
    *value = reads == ready_at ? VREG_OK_RT_STS_BIT : BIT(1);
    return 0;
}
'''
unit += source[start:end] + "\n"
unit += r'''
static int check(const char *name, int ready, int error, int want_rc,
                 bool want_enabled, int want_reads, int want_sleeps)
{
    struct qpnp_lcdb lcdb = {
        .base = 0xdc00,
        .bst = { .soft_start_us = 200, .vreg_ok_dbc_us = 32 },
        .ldo = { .soft_start_us = 200, .vreg_ok_dbc_us = 32 },
        .ncp = { .soft_start_us = 200, .vreg_ok_dbc_us = 32 },
    };
    reads = sleeps = 0;
    ready_at = ready;
    error_at = error;
    int rc = qpnp_lcdb_enable(&lcdb);
    if (rc == want_rc && lcdb.lcdb_enabled == want_enabled &&
        reads == want_reads && sleeps == want_sleeps)
        return 0;
    printf("FAIL %s: ready=%d error=%d rc=%d/%d enabled=%d/%d "
           "reads=%d/%d sleeps=%d/%d\n", name, ready, error, rc, want_rc,
           lcdb.lcdb_enabled, want_enabled, reads, want_reads,
           sleeps, want_sleeps);
    return 1;
}
int main(void)
{
    int failures = 0;
    for (int attempt = 1; attempt <= 10; attempt++) {
        failures += check("ready within poll budget", attempt, 0, 0,
                          true, attempt, attempt - 1);
        failures += check("preserve register read error", 0, attempt, -EIO,
                          false, attempt, attempt - 1);
    }
    failures += check("never ready", 0, 0, -ETIMEDOUT, false, 10, 10);
    printf("lcdb enable: %d failures across 21 cases\n", failures);
    return !!failures;
}
'''
with tempfile.TemporaryDirectory(prefix="x00td-lcdb-enable-") as directory:
    source_file = Path(directory) / "lcdb.c"
    binary = Path(directory) / "lcdb"
    source_file.write_text(unit)
    subprocess.run(
        ["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
         "-Wno-unused-parameter", str(source_file), "-o", str(binary)],
        check=True,
    )
    sys.exit(subprocess.run([str(binary)]).returncode)
