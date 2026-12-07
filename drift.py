"""Exact, duplicate-aware comparison of small CSV and gzip CSV snapshots."""
import csv
import gzip
import io
from collections import Counter

MAX_BYTES = 5_000_000

def parse(data, name):
    if not data:
        raise ValueError(f"{name}: zero bytes; not a valid snapshot")
    try:
        if name.lower().endswith(".gz") or data.startswith(b"\x1f\x8b"):
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("decoded snapshot exceeds 5 MB")
        rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = next(rows, [])
        if not header or any(not column.strip() for column in header) or len(set(header)) != len(header):
            raise ValueError("expected a CSV header with unique, nonblank columns")
        counts = Counter()
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"wrong number of fields near line {rows.line_num}")
            counts[tuple(row)] += 1
        return header, counts
    except (OSError, EOFError, UnicodeError, csv.Error, ValueError) as exc:
        raise ValueError(f"{name}: {exc}") from exc

def compare(left, right, left_name="baseline.csv", right_name="candidate.csv"):
    columns, baseline = parse(left, left_name)
    right_columns, candidate = parse(right, right_name)
    if columns != right_columns:
        raise ValueError("CSV headers differ; column names and order must match")
    changes = []
    for label, delta in (("missing", baseline - candidate), ("extra", candidate - baseline)):
        changes.extend({"kind": label, "copies": count, "row": row}
                       for row, count in sorted(delta.items()))
    return {"status": "drift" if changes else "match", "columns": columns,
            "baseline_rows": sum(baseline.values()), "candidate_rows": sum(candidate.values()),
            "matched_rows": sum((baseline & candidate).values()),
            "baseline_bytes": len(left), "candidate_bytes": len(right),
            "changes": changes}

def report(result):
    """Export spreadsheet-safe text cells while retaining exact values in the dashboard."""
    def safe(value):
        return "'" + value if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")) else value
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["change", "copies", *map(safe, result["columns"])])
    for change in result["changes"]:
        writer.writerow([change["kind"], change["copies"], *map(safe, change["row"])])
    return stream.getvalue()

def demos():
    left = b"id,region,amount\n" + b"".join(
        f"{i:05d},north,20\n".encode() for i in range(10000))
    drift = left.replace(b"09999,north,20\n", b"09998,north,20\n")
    return {"Equal counts, different data": (left, drift),
            "True match": (left, left), "Zero-byte candidate": (left, b"")}

