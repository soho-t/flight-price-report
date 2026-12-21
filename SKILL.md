---
name: flight-price-report
description: Search real-time flight prices via Google Flights, optimize holiday leave and multi-destination itineraries, pair flexible round-trip combos with LCC baggage cost and Taiwan leave-day calculations, and generate structured Traditional Chinese flight comparison reports. Use whenever the user asks to search flights, compare airfare prices, plan holiday/long-weekend trips (e.g. 連假請假怎麼飛最划算), compare multiple destinations, find flexible round-trip deals (e.g. 玩4~5天便宜來回機票), filter by arrival/departure time or nonstop/airline, or produce a structured flight price comparison report (機票比價、便宜機票、航班搜尋、機票報告).
---
# flight-price-report

Search live bookable flights with Google Flights, run multi-date or multi-destination scans, pair flexible round-trip combinations with LCC checked-baggage and leave-day math, and deliver a decision-ready Traditional Chinese flight comparison report.

## When to Use

- Searching one-way, fixed round-trip, or flexible round-trip flights (e.g., "桃園到福岡四月直飛玩4~5天便宜來回機票").
- Planning holiday or long-weekend trips to minimize leave days and cost (e.g., "端午請1天假去大阪最少待3晚，怎麼飛最划算？").
- Comparing multiple candidate destinations on the same dates (e.g., "六月週末從台北出發，東京、大阪、福岡哪裡最便宜？").
- Filtering flights by nonstop only, specific airlines or alliances, cabin class, passenger count, currency, departure window, or outbound arrival deadline (e.g., "中午前到", "18:00 後出發").
- Comparing LCC vs. full-service carriers (FSC) on a true apples-to-apples total cost including checked baggage.

## Core Design Principles

- **Native Live Data First**: Use Gemini's built-in Google Flights search (`google_flights:search_flights`) rather than local browser scraping so every fare corresponds to real, live bookable itineraries. Never fabricate flight numbers, times, or prices.
- **Apples-to-Apples Total Cost**: Low-cost carriers (LCC) advertise bare fares without checked baggage. Always add the round-trip LCC baggage estimate (default NT$2,000, or NT$1,000 per one-way leg; customizable by user) when ranking against full-service carriers (FSC).
- **Decision Over Data Dump**: Do not dump raw flight tables without synthesis. Always weigh total real cost (fare + baggage), flight timing quality, days played, and leave days required, then give a clear top recommendation.

## Workflow

### Step 1: Parse Requirements and Resolve Airport Codes

Extract the following parameters from the user's request (apply sensible defaults if omitted and state them briefly):

- **Origin**: Default to `TPE` (Taiwan Taoyuan) for Taiwan users unless specified. Check `references/airport-codes.md` to map Chinese/English city names to IATA codes (e.g., 台北 = TPE/TSA, 東京 = NRT/HND, 大阪 = KIX, 神戶 = UKB, 福岡 = FUK).
- **Destination(s)**: Single IATA code or a list of candidate destinations for multi-destination comparison.
- **Search Mode**:
  - `one-way`: Single direction over a date or date range.
  - `round-trip`: Fixed departure and return dates, or fixed stay length over a date range.
  - `flexible-roundtrip`: Date window + trip length range (e.g., 4 to 5 days inclusive) where outbound and return legs are scanned and paired for the best total price.
  - `holiday-pairs`: Holiday or long-weekend planning where you enumerate all valid `(departure_date, return_date)` pairs that satisfy the user's max leave days and minimum stay.
  - `multi-destination`: Parallel scans across 2 or more destinations for the same date window.
- **Constraints**: Cabin class (`ECONOMY_CLASS`, `PREMIUM_ECONOMY_CLASS`, `BUSINESS_CLASS`, `FIRST_CLASS`), passengers (default 1 adult), currency (default `TWD`), stops (`max_stops: 0` for nonstop), airline whitelist/blacklist (`include_airlines` / `exclude_airlines`), departure window (`earliest_departure_hour` / `latest_departure_hour`), outbound arrival deadline (`latest_arrival_hour`, e.g., 12 for "中午前到"), and LCC baggage budget (default NT$2,000 round-trip).

### Step 2: Resolve Calendar and Holiday Dates (When Needed)

For `holiday-pairs` or leave-day calculations:

- Anchor relative dates ("下週末", "四月", "端午連假") to the current date.
- If the user mentions a Taiwan public holiday (e.g., 228, 清明, 端午, 中秋, 國慶, 春節), verify the exact official holiday dates via `google:search` if not already known.
- Enumerate all valid `(depart, return)` date pairs that fit the requested stay length and leave-day budget.

### Step 3: Fetch Live Flights via Google Flights

Call `google_flights:search_flights` in parallel across the required date pairs, destinations, or legs:

- For **one-way** or **fixed round-trip / fixed-stay range**: Pass `trip`, `one_way`, `seating_classes`, `passengers`, `currency`, `filters`, and `sort_order: ["CHEAPEST"]`.
- For **holiday-pairs**: Issue parallel `google_flights:search_flights` calls for each candidate `(depart, return)` pair (keep to the top 5 to 8 most plausible pairs to stay fast).
- For **multi-destination**: Issue parallel `google_flights:search_flights` calls for each destination IATA code.
- For **flexible-roundtrip** across a broad window (e.g., an entire month): Search representative dates or use `departure_date_range` with `min_length_of_stay` / `max_length_of_stay`, or scan outbound and return one-way legs for candidate dates and combine them in Step 4.

### Step 4: Pair, Filter, and Calculate True Cost and Leave Days

When comparing multiple combinations (especially `flexible-roundtrip`, `holiday-pairs`, or mixed LCC/FSC results), run the bundled Python helper `scripts/combine_flights.py` in the sandbox to guarantee exact arithmetic and consistent filtering:

1. Save the structured flight results from Step 3 as JSON (`outbound.json` and `return.json`, or `pairs.json`).
2. Run `scripts/combine_flights.py` with the user's parameters:
   - `--min-days` / `--max-days`: Inclusive trip days (departure day = Day 1, return day = last day; e.g., 4/10 to 4/13 = 4 days 3 nights).
   - `--arrival-before`: Outbound arrival cutoff (e.g., `12:00`).
   - `--baggage-cost`: Round-trip LCC checked baggage cost in TWD (default `2000`; automatically split per leg if mixing LCC and FSC).
   - `--holidays`: Comma-separated YYYY-MM-DD public holiday dates so they are not counted as leave days.
   - `--filter-complete`: Drop incomplete entries missing airline, times, or price.

**Leave-Day Calculation Rules (Taiwan Workday Standard)**:

- Weekends (Saturday, Sunday) and listed public holidays cost `0` leave days.
- **Departure day**: If it is a weekday (and not a holiday), count as `1` leave day, EXCEPT when departure time is `22:00` or later (red-eye flight after work = `0` leave days).
- **Middle days**: Every weekday between departure and return (excluding holidays) counts as `1` leave day.
- **Return day**: Default `0` leave days if returning on a weekend/holiday, or follow the user's preference (standard `flight-report` convention treats departure day as leave and return day as `0` if arriving back on a non-workday or when explicitly noted; `combine_flights.py` reports both `leave_days_standard` and `leave_days_strict` so you can explain any weekday return clearly).

### Step 5: Generate the Structured Comparison Report

Format the final output in Traditional Chinese (zh-TW) using `references/report-template.md`:

- Lead directly with the top recommendation (best overall CP value, cheapest total cost, and best schedule/leave balance).
- Show **Ticket Fare**, **Est. LCC Baggage**, and **True Total Cost (TWD)** side by side so LCC and FSC options are directly comparable.
- Include exact dates, weekdays, airlines, flight numbers, departure/arrival times, stops, flight duration, inclusive trip days (X天Y夜), and leave days required.
- Add concise booking and timing tips (e.g., red-eye trade-offs, terminal/airport transfer notes, split-ticket baggage warnings if combining two separate one-way LCC tickets).
- If the report is a rich multi-option comparison or multi-destination guide that benefits from visual scanning, offer or deliver a clean structured report following the template.

## Gotchas

- **Do not compare bare LCC fares against FSC fares**: Always add the LCC baggage estimate (default NT$2,000 round-trip) when the user hasn't explicitly said "hand-carry only / 不用託運行李". If the user says hand-carry only, set `--baggage-cost 0`.
- **Day-count off-by-one errors**: In Taiwan travel planning, "玩4天" means 4 days 3 nights (inclusive: `return_date - depart_date + 1 = 4`), whereas `google_flights` `length_of_stay` is measured in nights (`return_date - depart_date = 3`). Always convert carefully!
- **330-day booking window**: Google Flights typically only returns fares up to ~330 days ahead. If the user asks further out, explain the window limit and offer the latest available proxy dates.
- **Separate one-way tickets vs. round-trip tickets**: Pairing two one-way LCC tickets is common and flexible, but for full-service airlines (FSC), a single round-trip ticket is often much cheaper than two one-way tickets. Prefer round-trip queries for FSCs.
- **Multi-airport cities**: Cities like Tokyo (NRT/HND), Osaka (KIX/ITM), Seoul (ICN/GMP), Taipei (TPE/TSA), and London (LHR/LGW/STN) have multiple airports. Note the exact airport code clearly in the report.
