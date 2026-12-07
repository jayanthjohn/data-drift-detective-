"""Run with python app.py; the demo listens only on localhost."""
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from drift import compare, demos, report

DEMOS = demos()
STYLE = """
body{margin:0 auto;max-width:960px;padding:clamp(20px,6vw,65px);background:#101725;color:#e9efff;font:16px system-ui}
h1{font-size:clamp(32px,7vw,61px);letter-spacing:-.055em;margin:12px 0}.eyebrow{color:#9baed2;letter-spacing:.16em;font-size:12px}
p{line-height:1.6}.muted{color:#bac7df}.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:28px 0}a{color:#d8e9ff}
.tabs a,.download{border:1px solid #476080;border-radius:8px;padding:10px;text-decoration:none}
.tabs [aria-current],.download{background:#d8e9ff;color:#142641}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px}
.metrics div,.panel{padding:18px;border-radius:12px;background:#19263b}.metrics strong{display:block;font-size:28px}
table{width:100%;text-align:left;border-collapse:collapse}td,th{border-bottom:1px solid #3b4d6b;padding:9px}
.panel{margin-top:20px;overflow:auto}.warn{color:#ffcf93}.ok{color:#a0f0ca}
"""

def render(index):
    tabs = "".join(f'<a href="/?case={i}"' + (' aria-current="page"' if i == index else '') +
                   f'>{escape(label)}</a>' for i, label in enumerate(DEMOS))
    name, pair = list(DEMOS.items())[index]
    try:
        result = compare(*pair)
    except ValueError as exc:
        body = f'<section class="panel"><h2 class="warn">Invalid snapshot</h2><p>{escape(str(exc))}</p><p>A zero-byte object is not the same as a CSV with a header and zero records.</p></section>'
    else:
        fmt = lambda v: f"{v:,}"
        labels = (("Baseline rows", "baseline_rows"), ("Candidate rows", "candidate_rows"),
                  ("Matching rows", "matched_rows"), ("Baseline bytes", "baseline_bytes"),
                  ("Candidate bytes", "candidate_bytes"))
        metrics = "".join(f'<div>{label}<strong>{fmt(result[key])}</strong></div>' for label,key in labels)
        columns = "".join(f'<th>{escape(col)}</th>' for col in result["columns"])
        rows = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in
                       (change["kind"], change["copies"], *change["row"])) + "</tr>"
                       for change in result["changes"])
        summary = (f'<h2 class="warn">Drift found</h2><p>One row is missing and another has an extra copy, despite the same count and byte size.</p>'
                   f'<table><thead><tr><th>Change</th><th>Copies</th>{columns}</tr></thead><tbody>{rows}</tbody></table>'
                   if rows else '<h2 class="ok">Exact match</h2><p>Every row and its number of copies match.</p>')
        body = (f'<div class="metrics">{metrics}</div><section class="panel">{summary}'
                f'<p><a class="download" href="/report.csv?case={index}">Download CSV report</a></p></section>')
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Data Drift Detective</title><style>{STYLE}</style><main><div class="eyebrow">RECONCILIATION LAB · SYNTHETIC DATA</div>'
            f'<h1>Data Drift Detective</h1><p class="muted">Same row count doesn’t mean the same data.</p>'
            f'<nav aria-label="Demo scenarios" class="tabs">{tabs}</nav><h2>{escape(name)}</h2>{body}</main></html>')

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        try:
            index = int(parse_qs(url.query).get("case", ["0"])[0])
            if not 0 <= index < len(DEMOS):
                raise ValueError()
        except ValueError:
            return self.send_error(400, "Unknown demo scenario")
        if url.path == "/":
            content, mime, filename = render(index), "text/html", None
        elif url.path == "/report.csv":
            try:
                content = report(compare(*list(DEMOS.values())[index]))
            except ValueError:
                return self.send_error(422, "Invalid snapshot has no report")
            mime, filename = "text/csv", "drift-report.csv"
        else:
            return self.send_error(404)
        payload = content.encode()
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(payload)

if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8000), Handler) as server:
        print("Data Drift Detective: http://127.0.0.1:8000", flush=True)
        server.serve_forever()
