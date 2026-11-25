// SPDX-License-Identifier: GPL-2.0
/* Diagnostic: force GENI UARTs runtime-suspended for system sleep.  An open
 * port's pm(OFF) is a pm_runtime_put_sync(), which cannot suspend while
 * device_prepare() holds a reference, so its SE clock (and XO) stays on.
 * Our device is registered last, so its suspend_late runs after every
 * UART's .suspend (console already suspended) and its resume_early runs
 * before their .resume. */
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
static const char * const names[] = { "a9c000.serial", "898000.serial" };
static struct device *uarts[ARRAY_SIZE(names)];
static bool forced[ARRAY_SIZE(names)];
static struct platform_device *pdev;

static int us_suspend_late(struct device *dev)
{
	int i, ret;
	for (i = 0; i < ARRAY_SIZE(names); i++) {
		if (!uarts[i]) continue;
		ret = pm_runtime_force_suspend(uarts[i]);
		forced[i] = !ret;
		pr_info("gts9p_uartsleep: %s force_suspend %d\n", names[i], ret);
	}
	return 0;
}
static int us_resume_early(struct device *dev)
{
	int i;
	for (i = ARRAY_SIZE(names) - 1; i >= 0; i--)
		if (forced[i]) { pm_runtime_force_resume(uarts[i]); forced[i] = false; }
	return 0;
}
static const struct dev_pm_ops us_pm = { LATE_SYSTEM_SLEEP_PM_OPS(us_suspend_late, us_resume_early) };
static struct platform_driver us_drv = { .driver = { .name = "gts9p-uartsleep", .pm = &us_pm } };

static int __init us_init(void)
{
	int i, ret;
	for (i = 0; i < ARRAY_SIZE(names); i++)
		uarts[i] = bus_find_device_by_name(&platform_bus_type, NULL, names[i]);
	ret = platform_driver_register(&us_drv);
	if (ret) goto put;
	pdev = platform_device_register_simple("gts9p-uartsleep", -1, NULL, 0);
	if (IS_ERR(pdev)) { platform_driver_unregister(&us_drv); ret = PTR_ERR(pdev); goto put; }
	return 0;
put:
	for (i = 0; i < ARRAY_SIZE(names); i++) put_device(uarts[i]);
	return ret;
}
static void __exit us_exit(void)
{
	int i;
	platform_device_unregister(pdev);
	platform_driver_unregister(&us_drv);
	for (i = 0; i < ARRAY_SIZE(names); i++) put_device(uarts[i]);
}
module_init(us_init);
module_exit(us_exit);
MODULE_DESCRIPTION("gts9p diagnostic: GENI UARTs off in system sleep");
MODULE_LICENSE("GPL");
