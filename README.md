# Data Drift Detective

Two snapshots can both contain **10,000 rows** and have **the same file size** while disagreeing. This demo finds the lost row and the duplicate that hid it, without needing cloud credentials or real data.

## Dashboard screenshots

### Equal counts and sizes, but one missing row and one extra copy

![Equal counts and sizes, but one missing row and one extra copy](docs/equal-count-drift.png)

### Exact match

![Exact match](docs/exact-match.png)

### Zero-byte candidate flagged as invalid

![Zero-byte candidate flagged as invalid](docs/zero-byte-input.png)

## Run it

Requires Python 3.10+. No dependencies.

```sh
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Switch between **Equal counts, different data**, **True match**, and **Zero-byte candidate**. The first case shows exactly which copies are missing or extra and lets you download the CSV report.

The UI uses synthetic scenarios only. To compare your own small CSV or gzip CSV snapshots locally, use the Python API:

```python
from pathlib import Path
from drift import compare, report

left, right = Path("baseline.csv"), Path("candidate.csv.gz")
result = compare(left.read_bytes(), right.read_bytes(), left.name, right.name)
Path("drift-report.csv").write_bytes(report(result).encode("utf-8"))
```

Comparison ignores row order but preserves duplicate counts and exact field values. Headers must match exactly and decoded inputs are capped at 5 MB each. A header-only CSV is valid; a zero-byte object is not. This is a small in-memory reference tool, not a distributed pipeline validator.

## Tests

```sh
python -m unittest -v
```
