# Industrial Energy Demand Monitor

**Sivasahoo | Electrical engineering / industrial analytics**

An offline Python prototype for calculating 15-minute electrical demand from per-minute meter data, identifying high demand, detecting data gaps, and producing a standalone operational dashboard. This is a simulation-ready engineering project, not a certified meter, live factory connection or automated protection relay.

## Hardware / Components Required

- One computer with Python 3.10+ and a web browser.
- No physical meter, microcontroller or other electronic components required for the offline synthetic-data demonstration.

## Why it matters

Factories can draw large amounts of power during overlapping motor starts and process loads. Understanding demand intervals helps identify where load scheduling and energy audits may be valuable. Unlike a simple peak-reading script, this implementation refuses to calculate demand for incomplete periods.

## Architecture

```mermaid
flowchart LR
    A[Meter export or synthetic CSV] --> B[Validate timestamps and power]
    B --> C[15-minute UTC aggregator]
    C --> D[Demand and energy]
    C --> E[Data completeness checks]
    D --> F[Threshold classification]
    E --> F
    F --> G[Offline HTML dashboard]
    F --> H[Interval CSV]
```

## Features

- Standard-library-only Python, no Internet or cloud account required.
- Time-zone-aware, UTC-aligned fixed demand periods; sorts unordered input.
- Duplicate, negative, non-finite, naive and off-minute values rejected.
- Warning and limit thresholds configurable from the CLI.
- Explicit INCOMPLETE status for partial or fully missing intervals.
- CSS dashboard and CSV export for audit and analysis.
- Deterministic synthetic factory profile, including a data gap and demand excursion.
- Reproducible unit tests.

## Run locally

Python 3.10+; no pip installation.

```sh
python demand_monitor.py --demo --limit 75 --warning 0.85 --output output
python -m unittest -v
```

Open `output/report.html` in any browser. The demo contains synthetic data, not physical factory readings.

To use a meter export, first convert it to a two-column CSV:

```csv
timestamp,kw
2026-12-01T08:00:00+00:00,36.0
2026-12-01T08:01:00+00:00,36.6
```

```sh
python demand_monitor.py --input meter.csv --limit 75 --output output
```

Each value must be **the average active power in kW over the subsequent one-minute interval**, not an instantaneous point or cumulative kWh counter. Supply one distinct UTC-offset timestamp per minute. Partial boundary periods and entire missing blocks are flagged; no interpolation occurs.

## Equations and status

For a complete 15-sample window, demand is the arithmetic mean of the 15 mean kW readings. Energy is the sum of minute energy: mean kW × 0.25 h. No demand or energy is reported for incomplete windows; total report energy is for complete periods only. Normal < warning ratio × limit; WARNING ≥ that threshold; LIMIT ≥ limit.

## Validation

On the provided synthetic profile with limit 75 kW and warning ratio 0.85:
- 8 periods, including 1 incomplete interval.
- Peak complete demand: 82 kW.
- 2 warning intervals and 1 limit interval.
- The gap is explicitly excluded from energy and peak calculations.

The desktop Python tests cover thresholds, missing data, duplicates, invalid readings, temporal alignment, normalization and generated outputs. Run the tests to reproduce the result. No real meter, PLC, Modbus adapter or electrical installation was tested.

## Extension plan

For a real installation, engineer a separately validated meter-acquisition layer and calibrated metering system; adapt intervals to tariff and meter specifications, and use qualified personnel for all electrical equipment. Do not connect this prototype directly to mains, actuators or safety systems. A complete period starts at a UTC quarter-hour boundary, not necessarily the utility's billing period.

## Repository files

- `demand_monitor.py`: CSV ingestion, analysis, demo generator and report CLI.
- `test_demand_monitor.py`: reproducible automated tests.
- `demo-input.csv`: generated synthetic input.
- `demo-intervals.csv`: example processed output.
- `demo-report.html`: static example dashboard; download and open locally.

Attribution: Sivasahoo. AI-assisted engineering prototype; no physical validation is claimed.
