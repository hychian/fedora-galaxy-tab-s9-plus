// SPDX-License-Identifier: GPL-2.0-only
/*
 * Test only: drop the "se" clock reference the debug-console UART
 * (a9c000.serial) leaves behind when it is unbound, to see whether that
 * clock is the last XO holder in system sleep.  The caller checks that the
 * enable count is exactly 1 and the device is unbound.
 */
#include <linux/clk.h>
#include <linux/module.h>
#include <linux/of.h>

static int __init clkdrop_init(void)
{
	struct device_node *np = of_find_node_by_path("/soc@0/geniqup@ac0000/serial@a9c000");
	struct clk *clk;

	if (!np)
		return -ENODEV;
	clk = of_clk_get_by_name(np, "se");
	of_node_put(np);
	if (IS_ERR(clk))
		return PTR_ERR(clk);
	clk_disable_unprepare(clk);
	clk_put(clk);
	pr_info("gts9p_clkdrop: dropped one reference on the console UART clock\n");
	return 0;
}

static void __exit clkdrop_exit(void)
{
}

module_init(clkdrop_init);
module_exit(clkdrop_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Test: drop the unbound console UART's leaked clock reference");
