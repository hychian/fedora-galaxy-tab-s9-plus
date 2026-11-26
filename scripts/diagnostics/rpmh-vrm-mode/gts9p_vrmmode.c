// SPDX-License-Identifier: GPL-2.0-only
/*
 * Diagnostic: vote an RPMh VRM mode for named resources, in the active or the
 * sleep set, through the RSC's regulator client device.
 *   insmod gts9p_vrmmode.ko names=smpg2,smpg4 set=active mode=6
 * Modes (PMIC5): SMPS 3 RET, 4 PFM, 6 AUTO, 7 PWM; LDO 3 RET, 4 LPM, 7 HPM.
 * The module does its work at load and fails the load on purpose afterwards,
 * so it can be loaded again with other arguments.
 */
#include <linux/device.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/string.h>
#include <soc/qcom/cmd-db.h>
#include <soc/qcom/rpmh.h>

static char *names = "";
module_param(names, charp, 0444);
static char *set = "active";
module_param(set, charp, 0444);
static int mode = -1;
module_param(mode, int, 0444);
static char *client = "17a00000.rsc:regulators-0";
module_param(client, charp, 0444);

static int __init vrm_init(void)
{
	enum rpmh_state state;
	struct device *dev;
	char *buf, *p, *name;
	int ret = 0;

	if (mode < 0 || mode > 7)
		return -EINVAL;
	if (!strcmp(set, "active"))
		state = RPMH_ACTIVE_ONLY_STATE;
	else if (!strcmp(set, "sleep"))
		state = RPMH_SLEEP_STATE;
	else if (!strcmp(set, "wake"))
		state = RPMH_WAKE_ONLY_STATE;
	else
		return -EINVAL;

	dev = bus_find_device_by_name(&platform_bus_type, NULL, client);
	if (!dev)
		return -ENODEV;

	buf = kstrdup(names, GFP_KERNEL);
	p = buf;
	while (p && (name = strsep(&p, ","))) {
		struct tcs_cmd cmd = { .data = mode };
		u32 addr;

		if (!*name)
			continue;
		addr = cmd_db_read_addr(name);
		if (!addr) {
			pr_err("vrmmode: %s not in cmd-db\n", name);
			ret = -ENOENT;
			continue;
		}
		cmd.addr = addr + 8;
		ret = rpmh_write(dev, state, &cmd, 1);
		pr_info("vrmmode: %s 0x%x %s mode=%d -> %d\n", name, cmd.addr, set, mode, ret);
	}
	kfree(buf);
	put_device(dev);
	return ret ? ret : -EAGAIN;	/* never stay loaded */
}
module_init(vrm_init);
MODULE_LICENSE("GPL");
