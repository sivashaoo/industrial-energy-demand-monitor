"""Industrial energy demand monitor, offline engineering prototype.
Maintainer: Sivasahoo. Python 3.10+, standard library only.
"""
import argparse
import csv
import html
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

UTC = timezone.utc
MINUTE = timedelta(minutes=1)
BLOCK = timedelta(minutes=15)

@dataclass(frozen=True)
class Reading:
    timestamp: datetime
    kw: float

@dataclass(frozen=True)
class Interval:
    start: datetime
    count: int
    kw: float | None
    kwh: float | None
    status: str

def read_csv(path: Path) -> list[Reading]:
    """Read interval-average kW readings for [timestamp, timestamp+1min)."""
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or not {"timestamp", "kw"}.issubset(reader.fieldnames):
            raise ValueError("CSV must contain timestamp and kw columns")
        for line, row in enumerate(reader, 2):
            try:
                ts = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                kw = float(row["kw"])
                if ts.tzinfo is None or ts.utcoffset() is None:
                    raise ValueError("timestamp requires UTC offset")
                ts = ts.astimezone(UTC)
                rows.append(Reading(ts, kw))
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValueError(f"Invalid reading at line {line}: {exc}") from exc
    return rows

def analyze(readings: list[Reading], limit: float, warning: float = 0.85) -> list[Interval]:
    """Aggregate UTC-aligned, non-overlapping 15-minute demand periods.
    Demand and energy are unknown if any minute is absent. No interpolation.
    """
    if not math.isfinite(limit) or limit <= 0:
        raise ValueError("Demand limit must be finite and positive")
    if not math.isfinite(warning) or not 0 < warning < 1:
        raise ValueError("Warning ratio must be between zero and one")
    if not readings:
        return []
    grouped = defaultdict(dict)
    seen = set()
    for row in readings:
        ts = row.timestamp
        if ts.tzinfo is None or ts.utcoffset() is None:
            raise ValueError("Timestamp requires timezone")
        ts = ts.astimezone(UTC)
        if ts.second or ts.microsecond:
            raise ValueError("Readings must align to one-minute boundaries")
        if ts in seen:
            raise ValueError(f"Duplicate timestamp: {ts.isoformat()}")
        seen.add(ts)
        if not math.isfinite(row.kw) or row.kw < 0:
            raise ValueError(f"Invalid kW at {ts.isoformat()}")
        start = ts.replace(minute=(ts.minute // 15) * 15)
        grouped[start][ts] = row.kw
    start, end = min(grouped), max(grouped)
    if (end - start) / BLOCK > 35040:
        raise ValueError("At most one year of interval span per run")
    result = []
    while start <= end:
        values = grouped.get(start, {})
        count = len(values)
        if count != 15:
            result.append(Interval(start, count, None, None, "INCOMPLETE"))
        else:
            kw = mean(values.values())
            kwh = kw / 4
            status = "LIMIT" if kw >= limit else "WARNING" if kw >= limit * warning else "NORMAL"
            result.append(Interval(start, count, kw, kwh, status))
        start += BLOCK
    return result

def write_intervals(path: Path, blocks: list[Interval]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["start_utc", "minutes_present", "demand_kw", "energy_kwh", "status"])
        for b in blocks:
            writer.writerow([b.start.isoformat(), b.count,
                             "" if b.kw is None else f"{b.kw:.3f}",
                             "" if b.kwh is None else f"{b.kwh:.3f}", b.status])

def report(path: Path, blocks: list[Interval], limit: float, warning: float) -> None:
    complete = [b for b in blocks if b.kw is not None]
    peak = max((b.kw for b in complete), default=None)
    energy = sum(b.kwh for b in complete)
    incomplete = len(blocks) - len(complete)
    rows = []
    peak_scale = max(limit, peak or 0)
    for b in blocks:
        val = "—" if b.kw is None else f"{b.kw:.2f}"
        kwh = "—" if b.kwh is None else f"{b.kwh:.2f}"
        pct = 0 if b.kw is None else b.kw / peak_scale * 100
        rows.append(f'<tr><td>{html.escape(b.start.strftime("%Y-%m-%d %H:%M"))}</td><td>{b.count}/15</td>'
                    f'<td>{val}</td><td><div class="track"><div class="bar {b.status.lower()}" '
                    f'style="width:{pct:.2f}%"></div></div></td><td>{kwh}</td>'
                    f'<td class="{b.status.lower()}">{b.status}</td></tr>')
    peak_text = "Unknown" if peak is None else f"{peak:.2f} kW"
    energy_text = "Unknown" if not complete else f"{energy:.2f} kWh"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Industrial demand monitor</title>
<style>
*{{box-sizing:border-box}}body{{background:#071b18;color:#d6e9de;font:15px system-ui,sans-serif;margin:0}}
main{{max-width:1100px;margin:auto;padding:32px 16px}}h1{{color:#f4fff8;font-size:clamp(28px,5vw,45px);margin:14px 0}}
.eyebrow{{color:#75eab2;letter-spacing:2px;font-size:12px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}}
.card,section{{background:#102b24;border:1px solid #31594b;border-radius:16px;padding:20px}}
.card b{{display:block;color:#f1fff5;font-size:26px;margin-top:12px}}section{{margin-top:20px;overflow-x:auto}}
table{{width:100%;border-collapse:collapse;text-align:left}}td,th{{padding:12px 8px;border-bottom:1px solid #31594b;white-space:nowrap}}
.track{{width:110px;height:10px;background:#24443b;border-radius:5px;overflow:hidden}}
.bar{{height:100%;background:#7ce7af}}.bar.warning{{background:#ffd48a}}.bar.limit{{background:#ff9292}}
td.warning{{color:#ffd48a}}td.limit{{color:#ff9292}}td.incomplete{{color:#aab6cc}}td.normal{{color:#7ce7af}}
small,p{{color:#acc9ba}}footer{{margin-top:26px;font-size:13px;color:#acc9ba}}
</style></head><body><main><div class="eyebrow">SIVASAHOO / INDUSTRIAL ENERGY LAB</div>
<h1>Demand monitoring report</h1><p>15-minute fixed intervals · UTC · offline analysis</p>
<div class="cards"><div class="card"><small>Peak complete interval</small><b>{peak_text}</b></div>
<div class="card"><small>Complete intervals only</small><b>{energy_text}</b></div>
<div class="card"><small>Demand limit</small><b>{limit:g} kW</b></div>
<div class="card"><small>Incomplete intervals</small><b>{incomplete}</b></div></div>
<section><h2>Interval demand &amp; alerts</h2><p>Warning at {warning*100:g}% of limit. LIMIT at or above {limit:g} kW.
Incomplete intervals are excluded from energy and peak calculations.</p>
<table><thead><tr><th>Start (UTC)</th><th>Samples</th><th>kW</th><th>Demand</th><th>kWh</th><th>Status</th></tr></thead><tbody>{''.join(rows)}</tbody></table></section>
<footer>Engineering prototype · data provenance depends on input CSV · not a revenue-grade meter or control system.</footer></main></body></html>"""
    path.write_text(page, encoding="utf-8")

def generate_demo(path: Path) -> None:
    """Deterministic synthetic factory profile; never describe as real measurements."""
    start = datetime(2026, 12, 1, 8, tzinfo=UTC)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "kw"])
        for i in range(120):
            if 62 <= i <= 64:  # intentionally missing measurements
                continue
            level = [36, 46, 56, 66, 61, 82, 70, 42][i // 15]
            kw = level + (i % 5 - 2) * 0.6
            writer.writerow([ (start + i * MINUTE).isoformat(), f"{kw:.2f}"])

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--input", type=Path, help="Read a timestamp,kw CSV")
    group.add_argument("--demo", action="store_true", help="Generate synthetic sensor CSV")
    parser.add_argument("--limit", type=float, default=75.0)
    parser.add_argument("--warning", type=float, default=0.85)
    parser.add_argument("--output", type=Path, default=Path("output"))
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=True)
        source = args.input
        if args.demo:
            source = args.output / "synthetic_readings.csv"
            generate_demo(source)
        blocks = analyze(read_csv(source), args.limit, args.warning)
        if not blocks:
            raise ValueError("No meter readings in the input")
        if not args.demo and source.resolve() in {(args.output / n).resolve() for n in ("intervals.csv", "report.html")}:
            raise ValueError("Input path would be overwritten")
        write_intervals(args.output / "intervals.csv", blocks)
        report(args.output / "report.html", blocks, args.limit, args.warning)
        print(f"{len(blocks)} intervals processed; {sum(b.status == 'INCOMPLETE' for b in blocks)} incomplete.")
        print(f"Report: {args.output / 'report.html'}")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
