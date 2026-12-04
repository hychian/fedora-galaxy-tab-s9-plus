// SPDX-License-Identifier: MIT
/*
 * gts9p-charger: the screen shown when the tablet is switched on by plugging
 * in a charger (Samsung's "LPM" boot), instead of starting the desktop.
 *
 * A rounded bar at the bottom of the screen, filled green to the battery's
 * charge, with the percentage above it.  The screen turns off after two
 * minutes; a press of the power button turns it back on (or off again), and
 * holding the power button starts the system.  Taking the charger away
 * powers the tablet off again, as One UI does.
 *
 * It draws straight to the display through DRM (a dumb buffer and cairo), so
 * it needs nothing of the desktop.  gts9p-charger-generator decides that this
 * boot is a charger boot and starts gts9p-charger.target instead of the
 * graphical one.
 *
 * Options (the service passes none but --rotation; the rest are for tests):
 *   --rotation 0|90|180|270  how the picture is turned on the portrait panel
 *   --screen-off SECONDS     default 120
 *   --key-device PATH        the power key's evdev node (default: found by name)
 *   --screenshot PATH        write every frame drawn to PATH as PNG
 *   --no-display WxH         draw into memory only (no DRM), for tests
 *   --test                   log instead of powering off; "boot" just exits
 *   --exit-after SECONDS     stop by itself (tests)
 */
#define _GNU_SOURCE
#include <cairo.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

#define LONG_PRESS_MS 1200
#define BATTERY_POLL_MS 2000
#define UNPLUGGED_GRACE_MS 5000
#define POWER_SUPPLY "/sys/class/power_supply"

static volatile sig_atomic_t stop;

static void logf_(const char *fmt, ...)
{
	va_list ap;
	va_start(ap, fmt);
	fputs("gts9p-charger: ", stderr);
	vfprintf(stderr, fmt, ap);
	fputc('\n', stderr);
	va_end(ap);
}

static int64_t now_ms(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (int64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

/* --- battery ------------------------------------------------------------- */

static bool read_text(const char *path, char *buf, size_t len)
{
	FILE *f = fopen(path, "re");
	if (!f)
		return false;
	bool ok = fgets(buf, (int)len, f) != NULL;
	fclose(f);
	if (ok)
		buf[strcspn(buf, "\n")] = 0;
	return ok;
}

static bool supply_attr(const char *name, const char *attr, char *buf, size_t len)
{
	char path[512];
	snprintf(path, sizeof(path), POWER_SUPPLY "/%s/%s", name, attr);
	return read_text(path, buf, len);
}

struct battery {
	int percent;      /* -1 unknown */
	bool charging;
	bool full;
	bool plugged;     /* some external supply is online */
};

/* The tablet's own battery: type Battery, not a device's (the S Pen's). */
static bool battery_name(char *out, size_t len)
{
	DIR *d = opendir(POWER_SUPPLY);
	struct dirent *e;
	bool found = false;
	char buf[64];

	if (!d)
		return false;
	while ((e = readdir(d))) {
		if (e->d_name[0] == '.')
			continue;
		if (!supply_attr(e->d_name, "type", buf, sizeof(buf)) || strcmp(buf, "Battery"))
			continue;
		if (supply_attr(e->d_name, "scope", buf, sizeof(buf)) && !strcmp(buf, "Device"))
			continue;
		if (!supply_attr(e->d_name, "capacity", buf, sizeof(buf)))
			continue;
		snprintf(out, len, "%s", e->d_name);
		found = true;
		if (strstr(e->d_name, "battery"))
			break;  /* sm5714-battery: prefer the obvious one */
	}
	closedir(d);
	return found;
}

static void read_battery(struct battery *b)
{
	static char name[256];
	char buf[64];
	DIR *d;
	struct dirent *e;

	memset(b, 0, sizeof(*b));
	b->percent = -1;
	if ((name[0] || battery_name(name, sizeof(name)))) {
		if (supply_attr(name, "capacity", buf, sizeof(buf)))
			b->percent = atoi(buf);
		if (supply_attr(name, "status", buf, sizeof(buf))) {
			b->charging = !strcmp(buf, "Charging");
			b->full = !strcmp(buf, "Full");
		}
	}
	if (b->percent > 100)
		b->percent = 100;
	if (b->full)
		b->percent = 100;

	d = opendir(POWER_SUPPLY);
	if (!d)
		return;
	while ((e = readdir(d))) {
		if (e->d_name[0] == '.')
			continue;
		if (!supply_attr(e->d_name, "type", buf, sizeof(buf)) || !strcmp(buf, "Battery"))
			continue;
		if (supply_attr(e->d_name, "online", buf, sizeof(buf)) && atoi(buf) > 0)
			b->plugged = true;
	}
	closedir(d);
	/* A battery that charges has a charger, whatever the supplies say. */
	if (b->charging)
		b->plugged = true;
}

static bool same_battery(const struct battery *a, const struct battery *b)
{
	return a->percent == b->percent && a->charging == b->charging &&
	       a->full == b->full && a->plugged == b->plugged;
}

/* --- display ------------------------------------------------------------- */

struct display {
	int fd;
	uint32_t conn_id, crtc_id, fb_id, handle, dpms_prop;
	drmModeModeInfo mode;
	uint32_t width, height, pitch;
	uint8_t *map;
	size_t size;
	bool on;
	cairo_surface_t *surface;
};

static bool open_card(struct display *d, const char *path)
{
	drmModeRes *res;
	bool ok = false;

	d->fd = open(path, O_RDWR | O_CLOEXEC);
	if (d->fd < 0)
		return false;
	res = drmModeGetResources(d->fd);
	if (!res)
		goto fail;
	for (int i = 0; i < res->count_connectors && !ok; i++) {
		drmModeConnector *c = drmModeGetConnector(d->fd, res->connectors[i]);
		if (!c)
			continue;
		/* The built-in panel; an external monitor is not ours to light. */
		if (c->connector_type == DRM_MODE_CONNECTOR_DSI && c->count_modes > 0) {
			d->conn_id = c->connector_id;
			d->mode = c->modes[0];
			for (int m = 0; m < c->count_modes; m++)
				if (c->modes[m].type & DRM_MODE_TYPE_PREFERRED)
					d->mode = c->modes[m];
			drmModeEncoder *enc = c->encoder_id ? drmModeGetEncoder(d->fd, c->encoder_id) : NULL;
			if (enc && enc->crtc_id)
				d->crtc_id = enc->crtc_id;
			for (int e = 0; !d->crtc_id && e < c->count_encoders; e++) {
				drmModeEncoder *pe = drmModeGetEncoder(d->fd, c->encoders[e]);
				for (int k = 0; pe && k < res->count_crtcs; k++)
					if (pe->possible_crtcs & (1u << k)) {
						d->crtc_id = res->crtcs[k];
						break;
					}
				drmModeFreeEncoder(pe);
			}
			drmModeFreeEncoder(enc);
			drmModeObjectProperties *props =
				drmModeObjectGetProperties(d->fd, d->conn_id, DRM_MODE_OBJECT_CONNECTOR);
			for (uint32_t p = 0; props && p < props->count_props; p++) {
				drmModePropertyRes *pr = drmModeGetProperty(d->fd, props->props[p]);
				if (pr && !strcmp(pr->name, "DPMS"))
					d->dpms_prop = pr->prop_id;
				drmModeFreeProperty(pr);
			}
			drmModeFreeObjectProperties(props);
			ok = d->crtc_id != 0;
		}
		drmModeFreeConnector(c);
	}
	drmModeFreeResources(res);
	if (ok)
		return true;
fail:
	close(d->fd);
	d->fd = -1;
	return false;
}

static bool display_open(struct display *d)
{
	char path[32];
	struct drm_mode_create_dumb create = {0};
	struct drm_mode_map_dumb map = {0};

	d->fd = -1;
	for (int i = 0; i < 8 && d->fd < 0; i++) {
		snprintf(path, sizeof(path), "/dev/dri/card%d", i);
		open_card(d, path);
	}
	if (d->fd < 0) {
		logf_("no DRM device with the built-in panel");
		return false;
	}
	if (drmSetMaster(d->fd) && errno != EINVAL)
		logf_("not DRM master (%s); drawing anyway", strerror(errno));
	d->width = d->mode.hdisplay;
	d->height = d->mode.vdisplay;
	create.width = d->width;
	create.height = d->height;
	create.bpp = 32;
	if (drmIoctl(d->fd, DRM_IOCTL_MODE_CREATE_DUMB, &create)) {
		logf_("dumb buffer: %s", strerror(errno));
		return false;
	}
	d->handle = create.handle;
	d->pitch = create.pitch;
	d->size = create.size;
	if (drmModeAddFB(d->fd, d->width, d->height, 24, 32, d->pitch, d->handle, &d->fb_id)) {
		logf_("framebuffer: %s", strerror(errno));
		return false;
	}
	map.handle = d->handle;
	if (drmIoctl(d->fd, DRM_IOCTL_MODE_MAP_DUMB, &map)) {
		logf_("map: %s", strerror(errno));
		return false;
	}
	d->map = mmap(NULL, d->size, PROT_READ | PROT_WRITE, MAP_SHARED, d->fd, map.offset);
	if (d->map == MAP_FAILED) {
		logf_("mmap: %s", strerror(errno));
		return false;
	}
	memset(d->map, 0, d->size);
	d->surface = cairo_image_surface_create_for_data(d->map, CAIRO_FORMAT_RGB24,
							 d->width, d->height, d->pitch);
	logf_("panel %ux%u on connector %u, crtc %u", d->width, d->height, d->conn_id, d->crtc_id);
	return true;
}

static void display_power(struct display *d, bool on)
{
	if (d->fd < 0) {
		d->on = on;
		return;
	}
	if (on) {
		if (d->dpms_prop)
			drmModeConnectorSetProperty(d->fd, d->conn_id, d->dpms_prop, DRM_MODE_DPMS_ON);
		if (drmModeSetCrtc(d->fd, d->crtc_id, d->fb_id, 0, 0, &d->conn_id, 1, &d->mode))
			logf_("mode set: %s", strerror(errno));
	} else if (d->dpms_prop) {
		if (drmModeConnectorSetProperty(d->fd, d->conn_id, d->dpms_prop, DRM_MODE_DPMS_OFF))
			logf_("DPMS off: %s", strerror(errno));
	} else {
		drmModeSetCrtc(d->fd, d->crtc_id, 0, 0, 0, NULL, 0, NULL);
	}
	d->on = on;
	logf_("screen %s", on ? "on" : "off");
}

static void display_flush(struct display *d)
{
	if (d->fd >= 0) {
		cairo_surface_flush(d->surface);
		/* Command-mode DSI panels update only when told. */
		drmModeDirtyFB(d->fd, d->fb_id, NULL, 0);
	}
}

/* --- drawing ------------------------------------------------------------- */

static void rounded(cairo_t *cr, double x, double y, double w, double h)
{
	double r = h / 2;
	cairo_new_sub_path(cr);
	cairo_arc(cr, x + w - r, y + r, r, -M_PI / 2, M_PI / 2);
	cairo_arc(cr, x + r, y + r, r, M_PI / 2, 3 * M_PI / 2);
	cairo_close_path(cr);
}

static void draw(cairo_surface_t *surface, int rotation, const struct battery *b)
{
	int pw = cairo_image_surface_get_width(surface);
	int ph = cairo_image_surface_get_height(surface);
	cairo_t *cr = cairo_create(surface);
	double lw = pw, lh = ph;

	cairo_set_source_rgb(cr, 0, 0, 0);
	cairo_paint(cr);
	switch (rotation) {
	case 90:
		cairo_translate(cr, pw, 0);
		cairo_rotate(cr, M_PI / 2);
		lw = ph, lh = pw;
		break;
	case 180:
		cairo_translate(cr, pw, ph);
		cairo_rotate(cr, M_PI);
		break;
	case 270:
		cairo_translate(cr, 0, ph);
		cairo_rotate(cr, -M_PI / 2);
		lw = ph, lh = pw;
		break;
	}

	double u = fmin(lw, lh) / 100;
	double bw = fmin(lw * 0.6, 70 * u), bh = 5 * u;
	double bx = (lw - bw) / 2, by = lh - 14 * u - bh;

	/* The track, then the charge clipped to it. */
	rounded(cr, bx, by, bw, bh);
	cairo_set_source_rgb(cr, 0.16, 0.16, 0.17);
	cairo_fill_preserve(cr);
	cairo_clip(cr);
	if (b->percent > 0) {
		cairo_rectangle(cr, bx, by, bw * b->percent / 100.0, bh);
		cairo_set_source_rgb(cr, 0.20, 0.78, 0.35);
		cairo_fill(cr);
	}
	cairo_reset_clip(cr);

	char text[16];
	if (b->percent >= 0)
		snprintf(text, sizeof(text), "%d%%", b->percent);
	else
		snprintf(text, sizeof(text), "–");
	cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD);
	cairo_set_font_size(cr, 9 * u);
	cairo_text_extents_t ext;
	cairo_text_extents(cr, text, &ext);
	cairo_move_to(cr, (lw - ext.width) / 2 - ext.x_bearing, by - 4 * u);
	cairo_set_source_rgb(cr, 1, 1, 1);
	cairo_show_text(cr, text);
	cairo_destroy(cr);
}

/* --- the power key ------------------------------------------------------- */

static int open_power_key(const char *path)
{
	char name[128], node[64];
	int fd;

	if (path) {
		fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
		if (fd < 0)
			logf_("%s: %s", path, strerror(errno));
		return fd;
	}
	for (int i = 0; i < 32; i++) {
		snprintf(node, sizeof(node), "/dev/input/event%d", i);
		fd = open(node, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
		if (fd < 0)
			continue;
		if (ioctl(fd, EVIOCGNAME(sizeof(name)), name) >= 0 && !strcmp(name, "pmic_pwrkey")) {
			/* Ours alone: nothing else acts on these presses. */
			if (ioctl(fd, EVIOCGRAB, 1))
				logf_("could not grab the power key: %s", strerror(errno));
			logf_("power key %s", node);
			return fd;
		}
		close(fd);
	}
	logf_("no power key found");
	return -1;
}

/* --- main ---------------------------------------------------------------- */

static void on_signal(int sig)
{
	(void)sig;
	stop = 1;
}

static void start_system(bool test)
{
	logf_("starting the system");
	if (test)
		return;
	/* Continue this boot to the desktop: no reboot, so the bootloader
	 * cannot decide on a charger boot again. */
	execl("/usr/bin/systemctl", "systemctl", "--no-block", "isolate", "graphical.target", NULL);
	logf_("systemctl: %s", strerror(errno));
}

int main(int argc, char **argv)
{
	int rotation = 90, screen_off_s = 120, exit_after_s = 0;
	const char *key_path = NULL, *screenshot = NULL, *no_display = NULL;
	bool test = false;

	for (int i = 1; i < argc; i++) {
		const char *a = argv[i], *v = i + 1 < argc ? argv[i + 1] : NULL;
		if (!strcmp(a, "--test")) {
			test = true;
		} else if (v && !strcmp(a, "--rotation")) {
			rotation = atoi(v), i++;
		} else if (v && !strcmp(a, "--screen-off")) {
			screen_off_s = atoi(v), i++;
		} else if (v && !strcmp(a, "--key-device")) {
			key_path = v, i++;
		} else if (v && !strcmp(a, "--screenshot")) {
			screenshot = v, i++;
		} else if (v && !strcmp(a, "--no-display")) {
			no_display = v, i++;
		} else if (v && !strcmp(a, "--exit-after")) {
			exit_after_s = atoi(v), i++;
		} else {
			fprintf(stderr, "usage: gts9p-charger [--rotation 0|90|180|270] [--screen-off S]"
				" [--key-device PATH] [--screenshot PNG] [--no-display WxH] [--test]"
				" [--exit-after S]\n");
			return 2;
		}
	}
	if (rotation != 0 && rotation != 90 && rotation != 180 && rotation != 270)
		rotation = 90;

	signal(SIGTERM, on_signal);
	signal(SIGINT, on_signal);

	struct display d = { .fd = -1 };
	if (no_display) {
		int w = 1752, h = 2800;
		sscanf(no_display, "%dx%d", &w, &h);
		d.surface = cairo_image_surface_create(CAIRO_FORMAT_RGB24, w, h);
	} else if (!display_open(&d)) {
		return 1;   /* the unit's OnFailure= starts the system instead */
	}

	int key = open_power_key(key_path);
	struct battery b, shown = { .percent = -2 };
	int64_t start = now_ms(), on_since = start, pressed_at = 0, unplugged_since = 0;
	int64_t last_poll = 0;
	bool long_fired = false, boot = false;

	read_battery(&b);
	logf_("battery %d%%, %s, charger %s", b.percent,
	      b.full ? "full" : b.charging ? "charging" : "not charging",
	      b.plugged ? "connected" : "not connected");
	display_power(&d, true);

	while (!stop && !boot) {
		int64_t now = now_ms();

		if (now - last_poll >= BATTERY_POLL_MS) {
			last_poll = now;
			read_battery(&b);
			if (b.plugged) {
				unplugged_since = 0;
			} else if (!unplugged_since) {
				unplugged_since = now;
				logf_("charger disconnected");
			} else if (now - unplugged_since >= UNPLUGGED_GRACE_MS) {
				logf_("still no charger: powering off");
				if (!test) {
					execl("/usr/bin/systemctl", "systemctl", "poweroff", NULL);
					logf_("systemctl: %s", strerror(errno));
				}
				unplugged_since = now;   /* in a test: say it again later */
			}
		}
		if (d.on && !same_battery(&b, &shown)) {
			draw(d.surface, rotation, &b);
			display_flush(&d);
			if (screenshot)
				cairo_surface_write_to_png(d.surface, screenshot);
			shown = b;
		}
		if (d.on && now - on_since >= (int64_t)screen_off_s * 1000)
			display_power(&d, false);
		if (pressed_at && !long_fired && now - pressed_at >= LONG_PRESS_MS) {
			long_fired = true;
			boot = true;
			break;
		}
		if (exit_after_s && now - start >= (int64_t)exit_after_s * 1000)
			break;

		struct pollfd p = { .fd = key, .events = POLLIN };
		int timeout = pressed_at && !long_fired ? 50 : 500;
		if (poll(&p, key >= 0 ? 1 : 0, timeout) > 0 && (p.revents & POLLIN)) {
			struct input_event ev[16];
			ssize_t n = read(key, ev, sizeof(ev));
			for (ssize_t i = 0; i < n / (ssize_t)sizeof(ev[0]); i++) {
				if (ev[i].type != EV_KEY || ev[i].code != KEY_POWER)
					continue;
				if (ev[i].value == 1) {
					pressed_at = now_ms();
					long_fired = false;
				} else if (ev[i].value == 0 && pressed_at) {
					if (!long_fired) {
						/* A short press: the screen on, or off again. */
						bool on = !d.on;
						display_power(&d, on);
						if (on) {
							on_since = now_ms();
							shown.percent = -2;   /* redraw */
						}
					}
					pressed_at = 0;
				}
			}
		}
	}

	if (boot) {
		if (!d.on)
			display_power(&d, true);
		/* Black until the desktop takes the display over. */
		cairo_t *cr = cairo_create(d.surface);
		cairo_set_source_rgb(cr, 0, 0, 0);
		cairo_paint(cr);
		cairo_destroy(cr);
		display_flush(&d);
		if (screenshot)
			cairo_surface_write_to_png(d.surface, screenshot);
		if (d.fd >= 0)
			drmDropMaster(d.fd);
		start_system(test);
	}
	return 0;
}
