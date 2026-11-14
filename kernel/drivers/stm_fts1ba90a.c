// SPDX-License-Identifier: GPL-2.0-only
/*
 * STMicroelectronics FTS1BA90A touchscreen (Galaxy Tab S9+, SM-X810).
 *
 * Samsung pairs this ST controller with its own host protocol, which is
 * neither mainline stmfts's FTS4 nor the FTS5 series: events are 16 bytes,
 * read with 0x60 (first event) and 0x61 (the rest), in Samsung's common
 * "sec_ts" coordinate layout.  Everything here was recovered from the
 * shipped X810 module stm_ts_fts1b90a.ko (fts_systemreset,
 * fts_wait_for_ready, fts_set_scanmode, fts_interrupt_handler); see
 * docs/gts9p/touchscreen.md.
 *
 * The controller boots its own flash firmware (v0x0016 on the owner's
 * unit); this driver never updates it.
 */

#include <linux/delay.h>
#include <linux/i2c.h>
#include <linux/input.h>
#include <linux/input/mt.h>
#include <linux/input/touchscreen.h>
#include <linux/interrupt.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/regulator/consumer.h>

#define FTS_CMD_READ_ONE_EVENT		0x60
#define FTS_CMD_READ_ALL_EVENT		0x61
#define FTS_CMD_CLEAR_ALL_EVENT		0x62
#define FTS_CMD_READ_CHIP_ID		0x22
#define FTS_CMD_SET_SCAN_MODE		0xa0
#define FTS_SCAN_MODE_ACTIVE		0x00
#define FTS_SCAN_MULTI_TOUCH		0x01

#define FTS_EVENT_SIZE			16
#define FTS_MAX_LEFT_EVENTS		31
#define FTS_MAX_FINGERS			10

/* event[0] bits 1:0 */
#define FTS_EID_COORDINATE		0
#define FTS_EID_STATUS			1
/* event[0] bits 7:6 of a coordinate event */
#define FTS_ACTION_PRESS		1
#define FTS_ACTION_MOVE			2
#define FTS_ACTION_RELEASE		3
/* Samsung touch types */
#define FTS_TTYPE_PALM			5

/* fts_wait_for_ready: status event, info type, id 0 */
#define FTS_READY_MASK			0x3c
#define FTS_READY_VALUE			0x08
#define FTS_ERROR_EVENT			0xf3
#define FTS_READY_TRIES			151
#define FTS_READY_POLL_MS		20

static const char * const fts_supplies[] = { "vdd", "avdd" };

struct fts_ts {
	struct i2c_client *client;
	struct input_dev *input;
	struct touchscreen_properties prop;
	struct regulator_bulk_data supplies[ARRAY_SIZE(fts_supplies)];
	u8 events[FTS_EVENT_SIZE * (FTS_MAX_LEFT_EVENTS + 1)];
};

static int fts_read(struct fts_ts *ts, u8 cmd, u8 *buf, size_t len)
{
	struct i2c_msg msg[2] = {
		{ .addr = ts->client->addr, .len = 1, .buf = &cmd },
		{ .addr = ts->client->addr, .flags = I2C_M_RD, .len = len, .buf = buf },
	};
	int ret = i2c_transfer(ts->client->adapter, msg, ARRAY_SIZE(msg));

	if (ret == ARRAY_SIZE(msg))
		return 0;
	return ret < 0 ? ret : -EIO;
}

static int fts_write(struct fts_ts *ts, const u8 *buf, size_t len)
{
	int ret = i2c_master_send(ts->client, buf, len);

	if (ret == len)
		return 0;
	return ret < 0 ? ret : -EIO;
}

/* Hardware register write 0x20000024 = 0x81: the stock fts_systemreset. */
static int fts_system_reset(struct fts_ts *ts)
{
	static const u8 reset[] = { 0xfa, 0x20, 0x00, 0x00, 0x24, 0x81 };

	return fts_write(ts, reset, sizeof(reset));
}

static int fts_wait_for_ready(struct fts_ts *ts)
{
	u8 ev[FTS_EVENT_SIZE];
	int i, ret;

	for (i = 0; i < FTS_READY_TRIES; i++) {
		ret = fts_read(ts, FTS_CMD_READ_ONE_EVENT, ev, sizeof(ev));
		if (!ret) {
			if ((ev[0] & FTS_READY_MASK) == FTS_READY_VALUE && !ev[1])
				return 0;
			if (ev[0] == FTS_ERROR_EVENT)
				dev_warn(&ts->client->dev,
					 "error event while waiting: %*ph\n",
					 8, ev);
		}
		msleep(FTS_READY_POLL_MS);
	}
	return -ETIMEDOUT;
}

static int fts_set_scan(struct fts_ts *ts, bool on)
{
	u8 cmd[] = { FTS_CMD_SET_SCAN_MODE, FTS_SCAN_MODE_ACTIVE,
		     on ? FTS_SCAN_MULTI_TOUCH : 0 };

	return fts_write(ts, cmd, sizeof(cmd));
}

static int fts_start(struct fts_ts *ts)
{
	struct device *dev = &ts->client->dev;
	static const u8 clear = FTS_CMD_CLEAR_ALL_EVENT;
	u8 id[5];
	int ret, try;

	for (try = 0; try < 3; try++) {
		ret = fts_system_reset(ts);
		if (!ret)
			ret = fts_wait_for_ready(ts);
		if (!ret)
			break;
		dev_warn(dev, "reset attempt %d failed: %d\n", try + 1, ret);
	}
	if (ret)
		return ret;

	if (!fts_read(ts, FTS_CMD_READ_CHIP_ID, id, sizeof(id)))
		dev_info(dev, "chip id %*ph\n", (int)sizeof(id), id);

	ret = fts_write(ts, &clear, 1);
	if (ret)
		return ret;

	return fts_set_scan(ts, true);
}

static void fts_report(struct fts_ts *ts, const u8 *ev)
{
	unsigned int tid = (ev[0] >> 2) & 0x0f;
	unsigned int action = ev[0] >> 6;
	unsigned int x = (ev[1] << 4) | (ev[3] >> 4);
	unsigned int y = (ev[2] << 4) | (ev[3] & 0x0f);
	unsigned int ttype = ((ev[6] >> 6) << 2) | (ev[7] >> 6);
	unsigned int z = ev[6] & 0x3f;

	if (tid >= FTS_MAX_FINGERS)
		return;

	input_mt_slot(ts->input, tid);
	if (action == FTS_ACTION_RELEASE) {
		input_mt_report_slot_inactive(ts->input);
		return;
	}
	if (action != FTS_ACTION_PRESS && action != FTS_ACTION_MOVE)
		return;

	input_mt_report_slot_state(ts->input,
				   ttype == FTS_TTYPE_PALM ? MT_TOOL_PALM :
				   MT_TOOL_FINGER, true);
	touchscreen_report_pos(ts->input, &ts->prop, x, y, true);
	input_report_abs(ts->input, ABS_MT_TOUCH_MAJOR, ev[4]);
	input_report_abs(ts->input, ABS_MT_TOUCH_MINOR, ev[5]);
	input_report_abs(ts->input, ABS_MT_PRESSURE, z);
}

static irqreturn_t fts_irq(int irq, void *data)
{
	struct fts_ts *ts = data;
	unsigned int left, i;
	int ret;

	ret = fts_read(ts, FTS_CMD_READ_ONE_EVENT, ts->events, FTS_EVENT_SIZE);
	if (ret)
		return IRQ_HANDLED;

	left = min_t(unsigned int, ts->events[7] & 0x3f, FTS_MAX_LEFT_EVENTS);
	if (left && fts_read(ts, FTS_CMD_READ_ALL_EVENT,
			     ts->events + FTS_EVENT_SIZE, left * FTS_EVENT_SIZE))
		left = 0;

	for (i = 0; i <= left; i++) {
		const u8 *ev = ts->events + i * FTS_EVENT_SIZE;

		if ((ev[0] & 0x03) == FTS_EID_COORDINATE)
			fts_report(ts, ev);
	}

	input_mt_sync_frame(ts->input);
	input_sync(ts->input);
	return IRQ_HANDLED;
}

static void fts_power_off(void *data)
{
	struct fts_ts *ts = data;

	regulator_bulk_disable(ARRAY_SIZE(ts->supplies), ts->supplies);
}

static int fts_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct fts_ts *ts;
	int i, ret;

	ts = devm_kzalloc(dev, sizeof(*ts), GFP_KERNEL);
	if (!ts)
		return -ENOMEM;
	ts->client = client;
	i2c_set_clientdata(client, ts);

	for (i = 0; i < ARRAY_SIZE(fts_supplies); i++)
		ts->supplies[i].supply = fts_supplies[i];
	ret = devm_regulator_bulk_get(dev, ARRAY_SIZE(ts->supplies), ts->supplies);
	if (ret)
		return ret;

	/* io (vdd) before analog (avdd), as Samsung's power sequence does. */
	ret = regulator_enable(ts->supplies[0].consumer);
	if (ret)
		return ret;
	ret = regulator_enable(ts->supplies[1].consumer);
	if (ret) {
		regulator_disable(ts->supplies[0].consumer);
		return ret;
	}
	ret = devm_add_action_or_reset(dev, fts_power_off, ts);
	if (ret)
		return ret;
	msleep(20);

	ts->input = devm_input_allocate_device(dev);
	if (!ts->input)
		return -ENOMEM;
	ts->input->name = "STM FTS1BA90A Touchscreen";
	ts->input->id.bustype = BUS_I2C;

	input_set_capability(ts->input, EV_ABS, ABS_MT_POSITION_X);
	input_set_capability(ts->input, EV_ABS, ABS_MT_POSITION_Y);
	touchscreen_parse_properties(ts->input, true, &ts->prop);
	input_set_abs_params(ts->input, ABS_MT_TOUCH_MAJOR, 0, 255, 0, 0);
	input_set_abs_params(ts->input, ABS_MT_TOUCH_MINOR, 0, 255, 0, 0);
	input_set_abs_params(ts->input, ABS_MT_PRESSURE, 0, 63, 0, 0);
	input_set_abs_params(ts->input, ABS_MT_TOOL_TYPE, 0, MT_TOOL_PALM, 0, 0);
	ret = input_mt_init_slots(ts->input, FTS_MAX_FINGERS, INPUT_MT_DIRECT);
	if (ret)
		return ret;

	ret = fts_start(ts);
	if (ret)
		return dev_err_probe(dev, ret, "controller did not come up\n");

	ret = devm_request_threaded_irq(dev, client->irq, NULL, fts_irq,
					IRQF_ONESHOT, "fts1ba90a", ts);
	if (ret)
		return ret;

	return input_register_device(ts->input);
}

static const struct of_device_id fts_of_match[] = {
	{ .compatible = "st,fts1ba90a" },
	{ }
};
MODULE_DEVICE_TABLE(of, fts_of_match);

static struct i2c_driver fts_driver = {
	.driver = {
		.name = "stm-fts1ba90a",
		.of_match_table = fts_of_match,
	},
	.probe = fts_probe,
};
module_i2c_driver(fts_driver);

MODULE_DESCRIPTION("STMicroelectronics FTS1BA90A touchscreen (Samsung protocol)");
MODULE_LICENSE("GPL");
