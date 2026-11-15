#!/bin/bash
# bench.sh RUNS SECONDS — on the PC: iperf3 TCP to the tablet (iperf3 -s -D
# running there), first PC→tablet (RX) then tablet→PC (-R); per-second values.
# Env: TABLET=tablet IP or name (required).
for r in $(seq "$1"); do for d in "" "-R"; do
 timeout $(( $2 + 15 )) iperf3 -c "${TABLET:?set TABLET}" -t "$2" $d -J 2>/dev/null | python3 -c '
import json,sys
try: j=json.load(sys.stdin)
except Exception: print(sys.argv[1],"no result"); sys.exit()
iv=[round(i["sum"]["bits_per_second"]/1e6) for i in j.get("intervals",[])]
e=j.get("end",{}); r=e.get("sum_received",{}).get("bits_per_second",0)/1e6
print(sys.argv[1], round(r,1), "Mbit/s retr", e.get("sum_sent",{}).get("retransmits"), "stalls", sum(1 for v in iv if v<2), iv)' "${d:-RX}"
done; done
