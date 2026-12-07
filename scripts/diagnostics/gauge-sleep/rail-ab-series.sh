#!/bin/sh
# SPDX-License-Identifier: MIT
#
# Daytime A/B of power rails in system sleep, for the SM-X810, in one boot:
# timed sleeps alternating between the shipped state (A) and RAILS voted off
# for sleep through qcom_rpmh_regulator.sleep_off (B), in the order A B B A
# per round so a steady drift of the battery level cancels out.
#
#   sudo RAILS=vreg_l1b_1p8,vreg_l16b_3p0 sh rail-ab-series.sh [ROUNDS]
#
# Each sleep lasts SECS (default 5400 s) and is measured from the gauge's raw
# SOC (gts9p_fgsleep, 1/256 %, in /var/tmp) and the CXSD residency.  Results
# go to LOG.  The tablet must run on battery: the series waits for the
# charger to be unplugged, and a sleep on the charger is noted and does not
# count.  sleep_off is cleared again at the end, and on any exit.
set -u

SECS=${SECS:-5400}
RAILS=${RAILS:?set RAILS to the regulator names, comma-separated}
LOG=${LOG:-/var/lib/gts9p-rail-ab.log}
BAT=/sys/class/power_supply/sm5714-battery
USB=/sys/class/power_supply/sm5714-usb/online
PARAM=/sys/module/qcom_rpmh_regulator/parameters/sleep_off
rounds=${1:-1}

log() { echo "$(date +%F_%T) $*" >> "$LOG"; sync; }
soc() { cat /sys/module/gts9p_fgsleep/parameters/soc; }
cxsd() { awk '/Accumulated/{print $3}' /sys/kernel/debug/qcom_stats/cxsd; }

[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 1; }
[ -w "$PARAM" ] || { echo "no $PARAM: kernel without sleep_off" >&2; exit 1; }
[ -d /sys/module/gts9p_fgsleep ] || insmod /var/tmp/gts9p_fgsleep.ko || exit 1
trap 'printf "" > "$PARAM"' EXIT INT TERM

measure() {
	arm=$1
	if [ "$arm" = B ]; then printf '%s' "$RAILS" > "$PARAM"; else printf '' > "$PARAM"; fi
	journalctl --sync; sleep 20
	s0=$(soc); c0=$(cxsd); t0=$(date +%s); u0=$(cat $USB)
	rtcwake -m no -s "$SECS" > /dev/null; echo mem > /sys/power/state; rc=$?
	sleep 3
	s1=$(soc); c1=$(cxsd); t1=$(date +%s); u1=$(cat $USB)
	d=$((s0 - s1)); el=$((t1 - t0))
	note=""
	[ "$u0$u1" = 00 ] || note=" ON-CHARGER(not counted)"
	log "$arm sleep_off='$(cat $PARAM)' rc=$rc irq=$(cat /sys/power/pm_wakeup_irq 2>/dev/null) soc $s0->$s1 (-$d) in ${el}s cxsd=$(((c1 - c0) / 19200000))s => ~$((d * 3828 * 36 / (el * 100))) mA$note"
	printf '' > "$PARAM"
}

if [ "$(cat $USB)" != 0 ]; then
	log "WAITING for the charger to be unplugged (capacity $(cat $BAT/capacity)%)"
	while [ "$(cat $USB)" != 0 ]; do sleep 60; done
	sleep 120
fi
log "START rails=$RAILS secs=$SECS rounds=$rounds capacity=$(cat $BAT/capacity)% kernel=$(uname -r)"
i=0
while [ $i -lt "$rounds" ]; do
	for arm in A B B A; do
		measure $arm
	done
	i=$((i + 1))
done
log FINISHED
