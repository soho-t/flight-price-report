#!/usr/bin/env python3
"""Combine outbound and return flight results, add LCC baggage costs,
calculate inclusive trip days and Taiwan leave days, and rank combos.

Usage:
  python3 combine_flights.py \
    --outbound-json outbound.json \
    --return-json return.json \
    --min-days 4 --max-days 5 \
    --arrival-before 12:00 \
    --baggage-cost 2000 \
    --holidays 2026-06-19 \
    --filter-complete \
    --top 15 \
    --output combos.json
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

LCC_CODES: Set[str] = {
    "IT", "MM", "TR", "GK", "3K", "JQ", "AK", "FD", "D7", "Z2", "QZ",
    "VJ", "5J", "7C", "TW", "LJ", "BX", "ZE", "RF", "UO", "9C", "ZG",
}

LCC_KEYWORDS: List[str] = [
    "tigerair", "虎航", "peach", "樂桃", "scoot", "酷航", "jetstar", "捷星",
    "airasia", "亞航", "亞洲航空", "vietjet", "越捷", "cebu pacific", "宿霧太平洋",
    "jeju air", "濟州航空", "t'way", "德威", "jin air", "真航空", "air busan", "釜山航空",
    "eastar", "易斯達", "aero k", "hk express", "香港快運", "spring airlines", "春秋",
    "zipair",
]


def parse_time_hhmm(raw: Optional[str]) -> Optional[int]:
    """Parse HH:MM (or strings like '10:05 AM on Fri, Apr 10') into minutes since midnight."""
    if not raw:
        return None
    text = str(raw).strip()
    m12 = re.search(r"(\d{1,2}):(\d{2})\s*([AaPp][Mm])", text)
    if m12:
        hour = int(m12.group(1))
        minute = int(m12.group(2))
        ampm = m12.group(3).upper()
        if ampm == "PM" and hour != 12:
            hour += 12
        elif ampm == "AM" and hour == 12:
            hour = 0
        return hour * 60 + minute
    m24 = re.search(r"(\d{1,2}):(\d{2})", text)
    if m24:
        hour = int(m24.group(1))
        minute = int(m24.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour * 60 + minute
    return None


def detect_lcc(flight: Dict[str, Any]) -> bool:
    """Detect whether a flight is operated by a low-cost carrier."""
    if "is_lcc" in flight and flight["is_lcc"] is not None:
        return bool(flight["is_lcc"])
    code = str(flight.get("airline_code") or "").strip().upper()
    if code in LCC_CODES:
        return True
    fn = str(flight.get("flight_number") or "").strip().upper()
    if len(fn) >= 2 and fn[:2] in LCC_CODES:
        return True
    airline = str(flight.get("airline") or "").lower()
    return any(kw in airline for kw in LCC_KEYWORDS)


def is_complete(flight: Dict[str, Any]) -> bool:
    """Return True if essential fields are present."""
    required = ("date", "airline", "departure_time", "arrival_time", "price")
    for key in required:
        val = flight.get(key)
        if val is None or str(val).strip() == "":
            return False
    try:
        return float(flight["price"]) > 0
    except (TypeError, ValueError):
        return False


def calc_leave_days(
    depart_date: datetime.date,
    return_date: datetime.date,
    depart_minutes: Optional[int],
    holidays: Set[datetime.date],
) -> Dict[str, int]:
    """Calculate leave days under standard (flight-report) and strict rules."""
    def is_workday(d: datetime.date) -> bool:
        return d.weekday() < 5 and d not in holidays

    standard = 0
    strict = 0

    if is_workday(depart_date):
        if depart_minutes is None or depart_minutes < 22 * 60:
            standard += 1
            strict += 1

    cur = depart_date + datetime.timedelta(days=1)
    while cur < return_date:
        if is_workday(cur):
            standard += 1
            strict += 1
        cur += datetime.timedelta(days=1)

    if return_date > depart_date and is_workday(return_date):
        strict += 1

    return {
        "leave_days_standard": standard,
        "leave_days_strict": strict,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Pair outbound and return flights with LCC baggage & leave calculation.")
    parser.add_argument("--outbound-json", required=True, help="Path to outbound flights JSON.")
    parser.add_argument("--return-json", required=True, help="Path to return flights JSON.")
    parser.add_argument("--min-days", type=int, default=2, help="Minimum inclusive trip days (depart=day 1).")
    parser.add_argument("--max-days", type=int, default=14, help="Maximum inclusive trip days.")
    parser.add_argument("--arrival-before", default=None, help="Outbound arrival deadline in HH:MM (e.g. 12:00).")
    parser.add_argument("--depart-after", default=None, help="Outbound departure lower bound in HH:MM (e.g. 18:00).")
    parser.add_argument("--baggage-cost", type=float, default=2000.0, help="Round-trip LCC baggage cost (split 50/50 per leg).")
    parser.add_argument("--holidays", default="", help="Comma-separated YYYY-MM-DD public holidays.")
    parser.add_argument("--max-leave-days", type=int, default=None, help="Optional filter for max standard leave days.")
    parser.add_argument("--filter-complete", action="store_true", help="Drop flights missing required fields.")
    parser.add_argument("--top", type=int, default=20, help="Number of top combos to keep.")
    parser.add_argument("--output", default=None, help="Optional path to write JSON results.")
    args = parser.parse_args()

    outbound_list = json.loads(Path(args.outbound_json).read_text(encoding="utf-8"))
    return_list = json.loads(Path(args.return_json).read_text(encoding="utf-8"))

    holidays: Set[datetime.date] = set()
    for token in args.holidays.split(","):
        token = token.strip()
        if token:
            holidays.add(datetime.date.fromisoformat(token))

    arrival_cutoff = parse_time_hhmm(args.arrival_before) if args.arrival_before else None
    depart_floor = parse_time_hhmm(args.depart_after) if args.depart_after else None
    per_leg_bag = args.baggage_cost / 2.0

    if args.filter_complete:
        outbound_list = [f for f in outbound_list if is_complete(f)]
        return_list = [f for f in return_list if is_complete(f)]

    combos: List[Dict[str, Any]] = []
    for ob in outbound_list:
        ob_date = datetime.date.fromisoformat(ob["date"])
        ob_arr = parse_time_hhmm(ob.get("arrival_time"))
        ob_dep = parse_time_hhmm(ob.get("departure_time"))

        if arrival_cutoff is not None and (ob_arr is None or ob_arr > arrival_cutoff):
            continue
        if depart_floor is not None and (ob_dep is None or ob_dep < depart_floor):
            continue

        ob_lcc = detect_lcc(ob)
        ob_bag = per_leg_bag if ob_lcc else 0.0

        for ret in return_list:
            ret_date = datetime.date.fromisoformat(ret["date"])
            inclusive_days = (ret_date - ob_date).days + 1
            if inclusive_days < args.min_days or inclusive_days > args.max_days:
                continue

            ret_lcc = detect_lcc(ret)
            ret_bag = per_leg_bag if ret_lcc else 0.0

            leave = calc_leave_days(ob_date, ret_date, ob_dep, holidays)
            if args.max_leave_days is not None and leave["leave_days_standard"] > args.max_leave_days:
                continue

            fare_total = round(float(ob["price"]) + float(ret["price"]), 2)
            baggage_total = round(ob_bag + ret_bag, 2)
            true_total = round(fare_total + baggage_total, 2)

            combos.append({
                "depart_date": ob["date"],
                "return_date": ret["date"],
                "days": inclusive_days,
                "nights": inclusive_days - 1,
                "leave_days_standard": leave["leave_days_standard"],
                "leave_days_strict": leave["leave_days_strict"],
                "fare_total": fare_total,
                "baggage_total": baggage_total,
                "true_total": true_total,
                "cost_per_day": round(true_total / inclusive_days, 2),
                "outbound": {**ob, "is_lcc": ob_lcc, "baggage_cost": ob_bag},
                "return": {**ret, "is_lcc": ret_lcc, "baggage_cost": ret_bag},
            })

    combos.sort(key=lambda x: (x["true_total"], x["leave_days_standard"], -x["days"]))
    result = {
        "total_combos_found": len(combos),
        "top_combos": combos[: args.top],
    }

    output_text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output_text, encoding="utf-8")
    else:
        sys.stdout.write(output_text + "\n")


if __name__ == "__main__":
    main()
