import os
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from run import app


class TestSecurityHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    def _extract_csrf(self, html_bytes: bytes) -> str:
        m = re.search(rb'name="csrf_token"\s+value="([^"]+)"', html_bytes)
        return m.group(1).decode("utf-8") if m else ""

    # 1. Missing production SECRET_KEY fails safely
    def test_01_missing_production_secret_key_fails(self):
        env = os.environ.copy()
        env["FLASK_ENV"] = "production"
        env["SECRET_KEY"] = ""
        env.pop("TESTING", None)
        proc = subprocess.run(
            [sys.executable, "-c", "import run"],
            cwd=os.path.dirname(__file__),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("SECRET_KEY", proc.stderr)

    # 2. Stable SECRET_KEY across restarts when configured + Vercel env detection
    def test_02_stable_secret_key_when_configured(self):
        env = os.environ.copy()
        env["FLASK_ENV"] = "production"
        env["SECRET_KEY"] = "test-stable-secret-key-for-verification"
        proc = subprocess.run(
            [sys.executable, "-c", "import run; print(run._is_prod, run.app.config['SESSION_COOKIE_SECURE'], run.app.secret_key)"],
            cwd=os.path.dirname(__file__),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("True True test-stable-secret-key-for-verification", proc.stdout)

    def test_02b_vercel_env_production_and_preview_detection(self):
        # VERCEL_ENV=production without SECRET_KEY must fail safely
        env_prod_no_key = os.environ.copy()
        env_prod_no_key.pop("FLASK_ENV", None)
        env_prod_no_key["VERCEL"] = "1"
        env_prod_no_key["VERCEL_ENV"] = "production"
        env_prod_no_key["SECRET_KEY"] = ""
        env_prod_no_key.pop("TESTING", None)
        proc_fail = subprocess.run(
            [sys.executable, "-c", "import run"],
            cwd=os.path.dirname(__file__),
            env=env_prod_no_key,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(proc_fail.returncode, 0)
        self.assertIn("SECRET_KEY", proc_fail.stderr)

        # VERCEL_ENV=production with SECRET_KEY enables production security config
        env_prod_ok = env_prod_no_key.copy()
        env_prod_ok["SECRET_KEY"] = "vercel-stable-secret"
        proc_ok = subprocess.run(
            [sys.executable, "-c", "import run; print(run._is_prod, run.app.config['SESSION_COOKIE_SECURE'], run.app.secret_key)"],
            cwd=os.path.dirname(__file__),
            env=env_prod_ok,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc_ok.returncode, 0)
        self.assertIn("True True vercel-stable-secret", proc_ok.stdout)

        # VERCEL_ENV=preview must NOT activate production detection
        env_prev = os.environ.copy()
        env_prev.pop("FLASK_ENV", None)
        env_prev["VERCEL"] = "1"
        env_prev["VERCEL_ENV"] = "preview"
        env_prev["SECRET_KEY"] = ""
        proc_prev = subprocess.run(
            [sys.executable, "-c", "import run; print(run._is_prod, run.app.config['SESSION_COOKIE_SECURE'])"],
            cwd=os.path.dirname(__file__),
            env=env_prev,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc_prev.returncode, 0)
        self.assertIn("False False", proc_prev.stdout)

    # 3. XSS payload handling
    def test_03_xss_payload_handling(self):
        payload = "<script>alert(1)</script>&\"'<b>"
        res = self.client.post("/api/huffman/encode", json={"text": payload})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        for ch in ("<", ">", "&", '"', "'"):
            self.assertIn(ch, data["codes"])
        # Verify Jinja Huffman templates do not interpolate raw char into innerHTML
        tpl_res = self.client.get("/huffman")
        self.assertEqual(tpl_res.status_code, 200)
        self.assertNotIn(b"chip.innerHTML =", tpl_res.data)
        vis_res = self.client.get("/huffman/visualize")
        self.assertEqual(vis_res.status_code, 200)
        self.assertNotIn(b"el.innerHTML =", vis_res.data)
        self.assertIn(b"charEl.textContent = ch;", vis_res.data)

    # 4. CSRF protection on HTML forms
    def test_04_csrf_protection_on_forms(self):
        # Missing CSRF token -> 400
        r_missing = self.client.post("/graph-coloring/matrix", data={"num_vertices": "3"})
        self.assertEqual(r_missing.status_code, 400)

        # Invalid CSRF token -> 400
        r_invalid = self.client.post(
            "/graph-coloring/matrix",
            data={"num_vertices": "3", "csrf_token": "invalid-token"},
        )
        self.assertEqual(r_invalid.status_code, 400)

        # Valid CSRF token -> 200
        page = self.client.get("/graph")
        token = self._extract_csrf(page.data)
        self.assertTrue(len(token) > 10)
        r_valid = self.client.post(
            "/graph-coloring/matrix",
            data={"num_vertices": "3", "csrf_token": token},
        )
        self.assertEqual(r_valid.status_code, 200)

    # 5. CORS behavior
    def test_05_cors_origin_restriction(self):
        r_evil = self.client.get("/api/health", headers={"Origin": "https://evil.example"})
        self.assertIsNone(r_evil.headers.get("Access-Control-Allow-Origin"))

        with patch.dict(os.environ, {"ALLOWED_ORIGINS": "https://app.example.com"}):
            r_ok = self.client.get("/api/health", headers={"Origin": "https://app.example.com"})
            self.assertEqual(r_ok.headers.get("Access-Control-Allow-Origin"), "https://app.example.com")
            self.assertIsNone(r_ok.headers.get("Access-Control-Allow-Credentials"))

    # 6. Security headers + conditional HSTS
    def test_06_security_headers(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.headers.get("X-Frame-Options"), "SAMEORIGIN")
        self.assertEqual(r.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertIsNotNone(r.headers.get("Permissions-Policy"))
        self.assertIn("default-src 'self'", r.headers.get("Content-Security-Policy", ""))
        self.assertIsNone(r.headers.get("Strict-Transport-Security"))

        r_https = self.client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
        self.assertIn("max-age=", r_https.headers.get("Strict-Transport-Security", ""))

    # 7. Oversized request rejection (> 2 MB)
    def test_07_oversized_request_rejected(self):
        huge_payload = '{"text":"' + ("A" * (2 * 1024 * 1024 + 100)) + '"}'
        r = self.client.post("/api/huffman/encode", data=huge_payload, content_type="application/json")
        self.assertEqual(r.status_code, 413)

    # 8. Invalid graph input
    def test_08_invalid_graph_inputs(self):
        self.assertEqual(self.client.post("/api/graph/color", json={"matrix": [[0, 1]]}).status_code, 400)
        self.assertEqual(self.client.post("/api/graph/color", json={"matrix": [[0, "x"], ["x", 0]]}).status_code, 400)
        self.assertEqual(self.client.post("/api/graph/color", json={"matrix": [[0] * 61 for _ in range(61)]}).status_code, 400)

    # 9. Invalid MST input
    def test_09_invalid_mst_inputs(self):
        self.assertEqual(
            self.client.post("/api/mst/run", json={"num_vertices": 31, "matrix": [[0] * 31 for _ in range(31)], "algorithm": "prim"}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/mst/run", json={"num_vertices": 2, "matrix": [[0, 1], [1, 0]], "algorithm": "dijkstra"}).status_code,
            400,
        )

    # 10. Invalid Huffman input
    def test_10_invalid_huffman_inputs(self):
        self.assertEqual(self.client.post("/api/huffman/encode", json={"text": 999}).status_code, 400)
        self.assertEqual(self.client.post("/api/huffman/decode", json={"encoded": 101, "codes": {"a": "0"}}).status_code, 400)

    # 11. Contact form validation & ADMIN_EMAIL handling
    def test_11_contact_validation(self):
        r_hdr = self.client.post("/contact", json={"name": "A", "email": "a@b.com\r\nBcc:x@y.com", "subject": "S", "message": "M"})
        self.assertEqual(r_hdr.status_code, 422)
        r_long = self.client.post("/contact", json={"name": "A" * 200, "email": "a@b.com", "subject": "S", "message": "M"})
        self.assertEqual(r_long.status_code, 422)

    def test_11b_contact_admin_email_configured_and_missing(self):
        payload = {"name": "Test User", "email": "user@example.com", "subject": "Help", "message": "Hello"}
        # Missing ADMIN_EMAIL must fail gracefully without falling back to an institutional email
        with patch.dict(os.environ, {"MAIL_USERNAME": "sender@example.com", "MAIL_PASSWORD": "app-password", "ADMIN_EMAIL": ""}):
            r_missing = self.client.post("/contact", json=payload)
            self.assertEqual(r_missing.status_code, 500)
            body = r_missing.get_json()
            self.assertFalse(body["success"])
            self.assertNotIn("nec.edu.in", r_missing.get_data(as_text=True))

        # Configured ADMIN_EMAIL preserves normal contact submission
        mail_ext = app.extensions["mail"]
        with patch.dict(os.environ, {"MAIL_USERNAME": "sender@example.com", "MAIL_PASSWORD": "app-password", "ADMIN_EMAIL": "dest@example.com"}), \
             patch("smtplib.SMTP") as mock_smtp, \
             patch.object(mail_ext, "send") as mock_send:
            mock_smtp.return_value.__enter__.return_value = mock_smtp.return_value
            r_ok = self.client.post("/contact", json=payload)
            self.assertEqual(r_ok.status_code, 200)
            self.assertTrue(r_ok.get_json()["success"])
            sent_msg = mock_send.call_args[0][0]
            self.assertEqual(sent_msg.recipients, ["dest@example.com"])

    # 12. Rate-limit behavior
    def test_12_rate_limit_enforced(self):
        app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = True
        try:
            with patch("smtplib.SMTP"):
                for _ in range(5):
                    self.client.post("/contact", json={"name": "", "email": "", "subject": "", "message": ""})
                r6 = self.client.post("/contact", json={"name": "", "email": "", "subject": "", "message": ""})
                self.assertEqual(r6.status_code, 429)
                self.assertIsNotNone(r6.headers.get("Retry-After"))
        finally:
            app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = False

    # 13 & 14. Safe exception responses & no secret disclosure
    def test_13_no_secret_or_traceback_disclosure(self):
        with patch("app.routes.api_routes.process_encode", side_effect=RuntimeError("SECRET_PATH_C:\\Users\\secret")):
            r = self.client.post("/api/huffman/encode", json={"text": "unique_trigger_for_err_test"})
            self.assertEqual(r.status_code, 500)
            body = r.get_data(as_text=True)
            self.assertNotIn("SECRET_PATH", body)
            self.assertNotIn("Traceback", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
