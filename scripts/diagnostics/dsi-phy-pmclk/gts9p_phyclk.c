// SPDX-License-Identifier: GPL-2.0
/* Diagnostic: drop the DSI PHY's pm_clk "iface" entry (which pm_clk keeps
 * prepared forever, holding XO on in sleep); restore it on unload. */
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/pm_clock.h>
#include <linux/clk-provider.h>
#include <linux/string.h>
#include <linux/device/bus.h>
#include <linux/pm.h>
#include <linux/clk.h>
/* mirrors drivers/base/power/clock_ops.c */
struct pm_clock_entry_m { struct list_head node; char *con_id; struct clk *clk; int status; bool enabled_when_prepared; };
static struct device *phy;
static int __init phyclk_init(void)
{
	phy = bus_find_device_by_name(&platform_bus_type, NULL, "ae95000.phy");
	if (!phy)
		return -ENODEV;
	{
		struct pm_subsys_data *psd = dev_to_psd(phy);
		struct pm_clock_entry_m *ce;
		struct clk *c = NULL;
		if (!psd) { put_device(phy); return -ENOENT; }
		list_for_each_entry(ce, &psd->clock_list, node)
			if (ce->con_id && !strcmp(ce->con_id, "iface")) c = ce->clk;
		if (!c) { put_device(phy); return -ENOENT; }
		pr_info("gts9p_phyclk: iface clk %s status %d\n", __clk_get_name(c), 0);
		pm_clk_remove_clk(phy, c);
	}
	pr_info("gts9p_phyclk: removed iface pm_clk from %s\n", dev_name(phy));
	return 0;
}
static void __exit phyclk_exit(void)
{
	int ret = pm_clk_add(phy, "iface");
	pr_info("gts9p_phyclk: re-added iface pm_clk: %d\n", ret);
	put_device(phy);
}
module_init(phyclk_init);
module_exit(phyclk_exit);
MODULE_LICENSE("GPL");
