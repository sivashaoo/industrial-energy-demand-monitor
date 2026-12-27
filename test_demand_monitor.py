import csv
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from demand_monitor import Reading, analyze, read_csv, generate_demo, write_intervals, report

START = datetime(2026, 1, 1, tzinfo=timezone.utc)

def readings(kw, count=15, offset=0):
    return [Reading(START + timedelta(minutes=offset+i), kw) for i in range(count)]

class DemandTests(unittest.TestCase):
    def test_energy_conversion(self):
        block = analyze(readings(60), 100)[0]
        self.assertEqual(block.kw, 60)
        self.assertEqual(block.kwh, 15)
        self.assertEqual(block.status, "NORMAL")

    def test_exact_warning(self):
        self.assertEqual(analyze(readings(85), 100)[0].status, "WARNING")

    def test_exact_limit(self):
        self.assertEqual(analyze(readings(100), 100)[0].status, "LIMIT")

    def test_missing_sample(self):
        block = analyze(readings(80, 14), 100)[0]
        self.assertEqual(block.status, "INCOMPLETE")
        self.assertIsNone(block.kwh)
        self.assertIsNone(block.kw)

    def test_entire_missing_interval(self):
        blocks = analyze(readings(10) + readings(20, offset=30), 100)
        self.assertEqual([b.count for b in blocks], [15, 0, 15])

    def test_partial_first_and_last(self):
        blocks = analyze(readings(50, 15, offset=5), 100)
        self.assertEqual([b.count for b in blocks], [10, 5])

    def test_out_of_order(self):
        self.assertEqual(analyze(readings(20)[::-1], 100)[0].kw, 20)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            analyze(readings(20) + readings(20, 1), 100)

    def test_invalid_kw(self):
        for kw in [-1, float("inf"), float("nan")]:
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                analyze(readings(kw), 100)

    def test_misaligned_timestamp(self):
        with self.assertRaises(ValueError):
            analyze([Reading(START + timedelta(seconds=1), 20)], 100)

    def test_naive_timestamp(self):
        with self.assertRaises(ValueError):
            analyze([Reading(START.replace(tzinfo=None), 20)], 100)

    def test_invalid_limits(self):
        for limit in [0, -2, float("nan"), float("inf")]:
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                analyze(readings(20), limit)

    def test_invalid_warning(self):
        for ratio in [0,1,-1,float("nan")]:
            with self.subTest(ratio=ratio), self.assertRaises(ValueError):
                analyze(readings(20), 100, ratio)

    def test_empty(self):
        self.assertEqual(analyze([], 100), [])

    def test_output_roundtrip(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            generate_demo(p/"data.csv")
            blocks = analyze(read_csv(p/"data.csv"), 75)
            self.assertEqual(len(blocks), 8)
            self.assertEqual([b.status for b in blocks], ["NORMAL","NORMAL","NORMAL","WARNING","INCOMPLETE","LIMIT","WARNING","NORMAL"])
            write_intervals(p/"intervals.csv", blocks)
            with (p/"intervals.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[4]["energy_kwh"], "")
            report(p/"report.html", blocks, 75, .85)
            page = (p/"report.html").read_text()
            self.assertIn("82.00 kW", page)
            self.assertIn("INCOMPLETE", page)

    def test_csv_timezone_normalized(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"data.csv"
            path.write_text("timestamp,kw\n2026-01-01T05:30:00+05:30,10\n")
            self.assertEqual(read_csv(path)[0].timestamp, START)

if __name__ == "__main__":
    unittest.main()
