#!/bin/sh
# SPDX-License-Identifier: MIT
#
# Sleep drain series for the SM-X810: three long s2idle sleeps across two
# boots, so a boot-to-boot difference can be told apart from a charge-level one.
#
#   reboot -> sleep 1 -> sleep 2 (same boot) -> reboot -> sleep 3 -> done
#
# Each sleep lasts SECS (default 3 h) and is measured from the battery gauge's
# raw SOC (gts9p_fgsleep, 1/256 %) and the CXSD residency (qcom_stats).  The
# results go to $LOG.  Runs as root on the tablet:
#
#   sudo sh sleep-drain-series.sh start      # reboots at once
#   sudo sh sleep-drain-series.sh stop       # abandon; removes the boot unit
#
# The series continues after each reboot through a one-shot systemd unit that
# this script installs and removes again at the end.  Waking the tablet by hand
# shortens that sleep; the log records the real duration.
set -u

SECS=${SECS:-10800}
DIR=/var/tmp
SELF=$DIR/sleep-drain-series.sh
STATE=/var/lib/gts9p-sleep-series.state
LOG=/var/lib/gts9p-sleep-series.log
UNIT=/etc/systemd/system/gts9p-sleep-series.service
BAT=/sys/class/power_supply/sm5714-battery

log() { echo "$(date +%F_%T) $*" >> "$LOG"; sync; }
soc() { cat /sys/module/gts9p_fgsleep/parameters/soc; }
cxsd() { awk '/Accumulated/{print $3}' /sys/kernel/debug/qcom_stats/cxsd; }

helpers() {
	[ -d /sys/module/gts9p_fgsleep ] || insmod "$DIR/gts9p_fgsleep.ko" || return 1
	[ -e /sys/kernel/debug/qcom_stats/cxsd ] || insmod "$DIR/qcom_stats.ko" || return 1
}

switches() {
	echo "switches: charge_off=$(cat /sys/module/samsung_wacom_w90xx/parameters/sleep_charge_off 2>/dev/null)" \
		"touch_off=$(cat /sys/module/stm_fts1ba90a/parameters/sleep_power_off 2>/dev/null)" \
		"uart=$(cat /sys/module/qcom_geni_serial/parameters/release_in_sleep 2>/dev/null)" \
		"mem_sleep=$(cat /sys/power/mem_sleep)"
}

measure() {
	name=$1
	journalctl --sync; sleep 20
	s0=$(soc); c0=$(cxsd); t0=$(date +%s); v0=$(cat $BAT/voltage_now)
	log "$name BEGIN soc=$s0 v=$v0 status=$(cat $BAT/status) $(switches)"
	rtcwake -m no -s "$SECS" > /dev/null; echo mem > /sys/power/state; rc=$?
	sleep 3
	s1=$(soc); c1=$(cxsd); t1=$(date +%s); v1=$(cat $BAT/voltage_now)
	d=$((s0 - s1)); el=$((t1 - t0))
	log "$name END rc=$rc irq=$(cat /sys/power/pm_wakeup_irq 2>/dev/null) soc $s0->$s1 (-$d) in ${el}s cxsd=$(((c1 - c0) / 19200000))s v=$v1 => ~$((d * 3828 * 36 / (el * 100))) mA"
}

install_unit() {
	cat > "$UNIT" <<EOF
[Unit]
Description=SM-X810 sleep drain series (diagnostic, removes itself)
After=multi-user.target gts9p-sleep-power.timer

[Service]
Type=oneshot
# Let the panel recovery cycle and gts9p-sleep-power (60 s) finish first.
ExecStartPre=/bin/sleep 180
ExecStart=/bin/sh $SELF continue

[Install]
WantedBy=multi-user.target
EOF
	systemctl daemon-reload
	systemctl enable gts9p-sleep-series.service > /dev/null 2>&1
}

remove_unit() {
	systemctl disable gts9p-sleep-series.service > /dev/null 2>&1
	rm -f "$UNIT"
	systemctl daemon-reload
}

case ${1:-} in
start)
	[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 1; }
	[ "$(readlink -f "$0")" = "$SELF" ] || cp "$0" "$SELF"
	for m in gts9p_fgsleep qcom_stats; do
		[ -f "$DIR/$m.ko" ] || { echo "missing $DIR/$m.ko" >&2; exit 1; }
	done
	[ -f "$LOG" ] && mv "$LOG" "$LOG.$(date +%Y%m%d%H%M%S)"
	echo 1 > "$STATE"
	install_unit
	log "START secs=$SECS capacity=$(cat $BAT/capacity)%"
	sync
	systemctl reboot
	;;
continue)
	stage=$(cat "$STATE" 2>/dev/null) || { remove_unit; exit 0; }
	boot=$(cat /proc/sys/kernel/random/boot_id)
	if ! helpers; then
		log "ABORT: could not load gts9p_fgsleep/qcom_stats"
		rm -f "$STATE"; remove_unit; exit 1
	fi
	case $stage in
	1)
		log "BOOT 1 $boot uptime=$(cut -d' ' -f1 /proc/uptime)s"
		echo 2 > "$STATE"; sync
		measure S1
		echo 3 > "$STATE"; sync
		measure S2
		echo 4 > "$STATE"
		log "REBOOT"
		systemctl reboot
		;;
	2 | 3)
		# A reset during sleep 1 or 2: note it and go on with the next boot.
		log "BOOT unexpected in stage $stage $boot: the previous sleep did not finish"
		echo 4 > "$STATE"; sync
		systemctl reboot
		;;
	4)
		log "BOOT 2 $boot uptime=$(cut -d' ' -f1 /proc/uptime)s"
		echo 5 > "$STATE"; sync
		measure S3
		rm -f "$STATE"; remove_unit
		log FINISHED
		chmod 644 "$LOG"
		;;
	*)
		log "BOOT unexpected in stage $stage $boot: the last sleep did not finish"
		rm -f "$STATE"; remove_unit
		log FINISHED
		chmod 644 "$LOG"
		;;
	esac
	;;
stop)
	rm -f "$STATE"; remove_unit
	log STOPPED
	;;
*)
	echo "usage: $0 start|stop" >&2; exit 2
	;;
esac
