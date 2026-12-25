"""Check charge status error handling and RPM tick conversion in CircleCI."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile


root = Path(sys.argv[1])
fg = (root / 'drivers/power/supply/qcom/qpnp-fg-gen3.c').read_text()
rpm = (root / 'drivers/soc/qcom/rpm_stats.c').read_text()


def function(source, signature):
    start = source.index(signature + '\n{')
    return source[start:source.index('\n}', start) + 2] + '\n'


unit = r'''
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
typedef uint64_t u64;
#define MSEC_PER_SEC 1000L
#define do_div(n, base) ((n) /= (base))
struct work_struct { int unused; };
struct fg_dev {
    int soc_reporting_ready, charge_status, prev_charge_status;
    int charge_type, charge_done;
};
static struct fg_dev battery;
static int status_rc, esr_rc, updates, releases, esr_calls;
union power_supply_propval { int intval; };
enum { POWER_SUPPLY_PROP_STATUS, POWER_SUPPLY_PROP_CHARGE_TYPE,
       POWER_SUPPLY_PROP_CHARGE_DONE };
#define container_of(work, type, member) (&battery)
#define batt_psy_initialized(fg) 1
#define pr_err(...) ((void)0)
#define fg_dbg(...) ((void)0)
#define fg_config_esr_sw(fg) (esr_calls++, esr_rc)
#define power_supply_get_property(psy, key, val) get_prop(key, val)
static int get_prop(int key, union power_supply_propval *prop) {
    if (key == POWER_SUPPLY_PROP_STATUS && status_rc)
        return status_rc;
    prop->intval = 2;
    return 0;
}
#define fg_cycle_counter_update(fg) (updates++)
#define fg_cap_learning_update(fg) ((void)0)
#define fg_charge_full_update(fg) 0
#define fg_adjust_recharge_soc(fg) 0
#define fg_adjust_recharge_voltage(fg) 0
#define fg_adjust_ki_coeff_dischg(fg) 0
#define fg_esr_fcc_config(fg) 0
static int fg_get_battery_temp(struct fg_dev *fg, int *temp) {
    *temp = 350;
    return 0;
}
#define fg_slope_limit_config(fg, temp) 0
#define fg_adjust_ki_coeff_full_soc(fg, temp) 0
#define fg_ttf_update(fg) ((void)0)
#define fg_relax(fg, reason) (releases++)
'''
unit += re.search(r'^#define MSM_ARCH_TIMER_FREQ\s+\d+$', rpm, re.M)[0] + '\n'
unit += function(rpm, 'static inline u64 get_time_in_msec(u64 counter)')
unit += function(fg, 'static void status_change_work(struct work_struct *work)')
unit += r'''
int main(void) {
    const u64 ticks[] = {0, 1, 19199, 19200, 19201, 9600000, 19199999,
                         19200000, 19219201, 123456789, UINT32_MAX, UINT64_MAX};
    for (unsigned i = 0; i < sizeof(ticks) / sizeof(*ticks); i++)
        assert(get_time_in_msec(ticks[i]) == ticks[i] / 19200);
    for (int i = 0; i < 4; i++) {
        status_rc = (i & 1) ? -ENODATA : 0;
        esr_rc = (i & 2) ? -EIO : 0;
        updates = releases = esr_calls = 0;
        battery = (struct fg_dev){.soc_reporting_ready = 1,
            .charge_status = 1, .prev_charge_status = 1};
        status_change_work(NULL);
        assert(releases == 1 && esr_calls == 1);
        assert(updates == !status_rc);
        assert(battery.charge_status == (status_rc ? 1 : 2));
        assert(battery.prev_charge_status == battery.charge_status);
    }
    puts("Power state checks passed (12 RPM and 4 charge status cases)");
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='x00td-power-') as tmp:
    source = Path(tmp) / 'power.c'
    binary = Path(tmp) / 'power'
    source.write_text(unit)
    subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', source, '-o', binary], check=True)
    subprocess.run([binary], check=True)
