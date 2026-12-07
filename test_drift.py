import gzip
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

from app import Handler
from drift import compare, demos, report

class ComparisonTests(unittest.TestCase):
    def test_equal_count_and_bytes_hide_drift(self):
        result = compare(*next(iter(demos().values())))
        self.assertEqual(result["status"], "drift")
        self.assertEqual(result["baseline_rows"], result["candidate_rows"])
        self.assertEqual(result["baseline_bytes"], result["candidate_bytes"])
        self.assertEqual(result["matched_rows"], 9999)
        self.assertEqual([(c["kind"], c["copies"], c["row"][0]) for c in result["changes"]],
                         [("missing", 1, "09999"), ("extra", 1, "09998")])

    def test_order_and_gzip(self):
        self.assertEqual(compare(b"i\n1\n2\n", gzip.compress(b"i\n2\n1\n"))["status"], "match")

    def test_empty_and_truncated(self):
        self.assertEqual(compare(b"i\n", gzip.compress(b"i\n"))["matched_rows"], 0)
        with self.assertRaisesRegex(ValueError, "zero bytes"):
            compare(b"i\n", b"")
        with self.assertRaises(ValueError):
            compare(b"i\n", gzip.compress(b"i\n")[:-4])

    def test_invalid_schema_and_rows(self):
        for invalid in (b"j\n1\n", b"i\n1,2\n", b"i,i\n1,2\n"):
            with self.assertRaises(ValueError):
                compare(b"i\n1\n", invalid)

    def test_formula_text_escaped_in_report(self):
        result = compare(b"i\n=1\n", b"i\n")
        self.assertIn("'=1", report(result))
        self.assertEqual(result["changes"][0]["row"], ("=1",))

    def test_http_dashboard_and_download(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                for path, expected in (("/", b"Drift found"), ("/?case=1", b"Exact match"),
                                       ("/?case=2", b"Invalid snapshot")):
                    with urlopen(base + path, timeout=5) as response:
                        self.assertIn(expected, response.read())
                with urlopen(base + "/report.csv", timeout=5) as response:
                    self.assertIn("attachment", response.headers["Content-Disposition"])
                    self.assertIn(b"extra,1,09998", response.read())
                with self.assertRaises(HTTPError) as error:
                    urlopen(base + "/report.csv?case=2", timeout=5)
                self.assertEqual(error.exception.code, 422)
                error.exception.close()
            finally:
                server.shutdown()
                thread.join()

if __name__ == "__main__":
    unittest.main()
