// SPDX-License-Identifier: GPL-2.0-only
/*
 * Diagnostic: read the SM5714 gauge around system sleep.
 *   soc      raw SOC (1/256 %)
 *   log      current and current_avg (mA) just before suspend, at the first
 *            moment of resume, then every 100 ms for 4 s
 * Reads through the adapter under the bus lock, as the gauge driver does.
 */
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/workqueue.h>
#include <linux/ktime.h>

#define BUS 7
#define ADDR 0x71

static struct i2c_adapter *adap;
static struct platform_device *pdev;
static char logbuf[4096];
static size_t loglen;
static ktime_t t_resume;
static struct delayed_work sample_work;
static int samples;

static int sram(u8 a)
{
	union i2c_smbus_data d;
	int ret;

	i2c_lock_bus(adap, I2C_LOCK_SEGMENT);
	d.word = a;
	ret = __i2c_smbus_xfer(adap, ADDR, 0, I2C_SMBUS_WRITE, 0x8c, I2C_SMBUS_WORD_DATA, &d);
	if (!ret)
		ret = __i2c_smbus_xfer(adap, ADDR, 0, I2C_SMBUS_READ, 0x8d, I2C_SMBUS_WORD_DATA, &d);
	i2c_unlock_bus(adap, I2C_LOCK_SEGMENT);
	return ret ? ret : d.word;
}

static int ma(u8 a)
{
	int raw = sram(a);
	int v;

	if (raw < 0)
		return -99999;
	v = ((raw & 0x7fff) * 1000) / 2044;
	return (raw & 0x8000) ? -v : v;
}

static void add(const char *tag)
{
	if (loglen < sizeof(logbuf) - 64)
		loglen += scnprintf(logbuf + loglen, sizeof(logbuf) - loglen,
				    "%s t=%lldms cur=%d avg=%d\n", tag,
				    ktime_ms_delta(ktime_get(), t_resume),
				    ma(0x05), ma(0x09));
}

static void sample_fn(struct work_struct *w)
{
	add("s");
	if (++samples < 6)
		schedule_delayed_work(&sample_work, msecs_to_jiffies(100));
}

static int fg_suspend(struct device *dev)
{
	cancel_delayed_work_sync(&sample_work);
	loglen = 0;
	t_resume = ktime_get();
	add("suspend");
	return 0;
}

static int fg_resume_early(struct device *dev)
{
	t_resume = ktime_get();
	add("early");
	return 0;
}

static int fg_resume(struct device *dev)
{
	add("resume");
	samples = 0;
	schedule_delayed_work(&sample_work, msecs_to_jiffies(100));
	return 0;
}

static const struct dev_pm_ops fg_pm = {
	SYSTEM_SLEEP_PM_OPS(fg_suspend, fg_resume)
	.resume_early = fg_resume_early,
};

static struct platform_driver fg_drv = {
	.driver = { .name = "gts9p-fgsleep", .pm = pm_sleep_ptr(&fg_pm) },
};

static int soc_get(char *buf, const struct kernel_param *kp)
{
	return sysfs_emit(buf, "%d\n", sram(0x00));
}
static const struct kernel_param_ops soc_ops = { .get = soc_get };
module_param_cb(soc, &soc_ops, NULL, 0444);

static int log_get(char *buf, const struct kernel_param *kp)
{
	return sysfs_emit(buf, "%.*s", (int)min_t(size_t, loglen, PAGE_SIZE - 1), logbuf);
}
static const struct kernel_param_ops log_ops = { .get = log_get };
module_param_cb(log, &log_ops, NULL, 0444);

static int __init fg_init(void)
{
	int ret;

	adap = i2c_get_adapter(BUS);
	if (!adap)
		return -ENODEV;
	INIT_DELAYED_WORK(&sample_work, sample_fn);
	ret = platform_driver_register(&fg_drv);
	if (ret)
		goto put;
	pdev = platform_device_register_simple("gts9p-fgsleep", -1, NULL, 0);
	if (IS_ERR(pdev)) {
		ret = PTR_ERR(pdev);
		platform_driver_unregister(&fg_drv);
		goto put;
	}
	return 0;
put:
	i2c_put_adapter(adap);
	return ret;
}

static void __exit fg_exit(void)
{
	platform_device_unregister(pdev);
	platform_driver_unregister(&fg_drv);
	cancel_delayed_work_sync(&sample_work);
	i2c_put_adapter(adap);
}
module_init(fg_init);
module_exit(fg_exit);
MODULE_LICENSE("GPL");
