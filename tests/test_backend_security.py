import ast
import importlib.util
import io
import os
import py_compile
import re
import sys
import types
import unittest
from unittest.mock import MagicMock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def read_rel(rel_path: str) -> str:
    with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
        return f.read()


class BackendSecurityTests(unittest.TestCase):
    def test_all_modified_python_files_compile(self):
        files = [
            "backend/main.py",
            "backend/capture.py",
            "backend/face_engine.py",
            "backend/db.py",
            "backend/attendance.py",
            "backend/train.py",
            "backend/test.py",
            "AutoSlideX/backend/main.py",
            "AutoSlideX/backend/pptx_generator.py",
            "PaperVista/backend/main.py",
            "Kardivo/backend/main.py",
            "Kardivo/backend/id_card.py",
            "Smart Career Guidance System/backend/main.py",
            "Smart Career Guidance System/backend/db.py",
            "Smart Career Guidance System/backend/user_supabase.py",
            "Smart Career Guidance System/backend/verify_setup.py",
        ]
        for rel in files:
            py_compile.compile(os.path.join(ROOT, rel), doraise=True)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "Smart Career Guidance System/backend/user.py")))

    def test_attendance_capture_no_hardcoded_secrets_and_validates_inputs(self):
        src = read_rel("backend/capture.py")
        self.assertNotIn("dahfnjfof", src)
        self.assertNotIn("789849686741558", src)
        self.assertNotIn("8VrK2atnJ2Bkl6lOBNz8xdE_ToI", src)

        sys.modules.setdefault("cloudinary", MagicMock())
        sys.modules.setdefault("cloudinary.uploader", MagicMock())
        spec = importlib.util.spec_from_file_location("capture", os.path.join(ROOT, "backend/capture.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        self.assertEqual(mod.sanitize_path_segment("../../etc/passwd"), "etcpasswd")
        self.assertEqual(mod.sanitize_path_segment("22100BTAIMLM11277"), "22100BTAIMLM11277")

        token = mod.generate_guest_token()
        self.assertRegex(token, r"^guest_\d{8}_[0-9a-f]{12}$")

        # Reject invalid/oversized image payloads
        try:
            import PIL  # noqa: F401
            self.assertFalse(mod.validate_image(b"not an image"))
        except ImportError:
            pass
        self.assertFalse(mod.validate_image(b"x" * (mod.MAX_IMAGE_BYTES + 1)))

        # Reject non-HTTPS and SSRF loopback/private/link-local URLs in download_from_url
        self.assertIsNone(mod.download_from_url("http://169.254.169.254/latest/meta-data/"))
        self.assertIsNone(mod.download_from_url("https://169.254.169.254/latest/meta-data/"))
        self.assertIsNone(mod.download_from_url("https://127.0.0.1/secret.png"))
        self.assertIsNone(mod.download_from_url("https://localhost/secret.png"))
        self.assertIsNone(mod.download_from_url("file:///etc/passwd"))

    def test_attendance_models_avoid_pickle(self):
        train_src = read_rel("backend/train.py")
        test_src = read_rel("backend/test.py")
        self.assertNotIn("import pickle", train_src)
        self.assertNotIn("pickle.dumps", train_src)
        self.assertNotIn("import pickle", test_src)
        self.assertNotIn("pickle.loads", test_src)

    def test_attendance_main_security_controls(self):
        src = read_rel("backend/main.py")
        test_src = read_rel("backend/test.py")
        self.assertNotIn('allow_origins=["*"]', src)
        self.assertIn("_require_debug_enabled()", src)
        self.assertIn("read_validated_image(", src)
        self.assertIn("security_guard_middleware", src)
        self.assertIn("_verify_clerk_jwt", src)
        self.assertNotIn('status_code=500, detail=str(e)', src)
        self.assertNotIn("f'Recognition error: {str(e)}'", test_src)

    def test_autoslidex_bounds_and_safe_formats(self):
        main_src = read_rel("AutoSlideX/backend/main.py")
        pptx_src = read_rel("AutoSlideX/backend/pptx_generator.py")
        self.assertNotIn('allow_origins=["*"]', main_src)
        self.assertRegex(main_src, r"num_slides:\s*int\s*=\s*Field\(.*ge=1.*le=20")
        self.assertRegex(main_src, r"slides:\s*List\[SlideContent\]\s*=\s*Field\(.*max_length=20")
        self.assertIn("max_output_tokens=2048", main_src)
        self.assertIn("_validate_uuid(", main_src)
        self.assertIn("security_guard_middleware", main_src)
        self.assertNotRegex(main_src, r"\n\s*except:\s*\n")
        self.assertNotIn("'wmf'", pptx_src)
        self.assertNotIn("\nimport re\n", pptx_src)
        self.assertIn("MAX_IMAGE_BYTES", pptx_src)
        self.assertIn("Image.MAX_IMAGE_PIXELS = 25_000_000", pptx_src)

    def test_papervista_bounds_and_health_check(self):
        src = read_rel("PaperVista/backend/main.py")
        self.assertIn('Literal["MST-1", "MST-2", "End-Sem"]', src)
        self.assertNotIn("detail=f\"Failed to generate questions: {error_msg}\"", src)
        self.assertNotIn("def list_available_models", src)
        self.assertNotIn("class Question(", src)
        self.assertIn("security_guard_middleware", src)
        # /health must not invoke list_available_models()
        health_match = re.search(r"async def health_check\(\):.*?(?=\n@app\.|\Z)", src, re.S)
        self.assertIsNotNone(health_match)
        self.assertNotIn("list_available_models", health_match.group(0))

    def test_kardivo_validation_cors_and_runtime(self):
        main_src = read_rel("Kardivo/backend/main.py")
        card_src = read_rel("Kardivo/backend/id_card.py")
        self.assertNotIn("allow_origin_regex", main_src)
        self.assertIn("Image.MAX_IMAGE_PIXELS = 25_000_000", main_src)
        self.assertIn("Image.MAX_IMAGE_PIXELS = 25_000_000", card_src)

        from fastapi.testclient import TestClient
        kardivo_dir = os.path.join(ROOT, "Kardivo/backend")
        sys.path.insert(0, kardivo_dir)
        try:
            spec = importlib.util.spec_from_file_location("kardivo_main", os.path.join(kardivo_dir, "main.py"))
            kmod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(kmod)
            client = TestClient(kmod.app)

            bad_len = client.get("/", headers={"Content-Length": "not-a-number"})
            self.assertEqual(bad_len.status_code, 400)

            bad_fmt = client.post("/api/generate", data={"fmt": "svg"})
            self.assertEqual(bad_fmt.status_code, 422)
            self.assertEqual(bad_fmt.json().get("field"), "fmt")
        finally:
            sys.path.remove(kardivo_dir)
            sys.modules.pop("id_card", None)

    def test_attendance_runtime_validation_auth_and_exceptions(self):
        from fastapi.testclient import TestClient

        backend_dir = os.path.join(ROOT, "backend")
        sys.path.insert(0, backend_dir)
        saved_modules = {k: sys.modules.get(k) for k in ("db", "capture", "train", "test", "attendance", "face_engine")}
        old_token = os.environ.get("ATTENDANCE_API_TOKEN")
        try:
            fake_db = types.ModuleType("db")
            fake_db.supabase = MagicMock()
            fake_db.create_guest = MagicMock(return_value=None)
            fake_db.store_file_record = MagicMock()
            fake_db.store_teacher_file = MagicMock()
            fake_db.store_guest_file = MagicMock()
            fake_db.health_check = MagicMock(return_value=True)
            sys.modules["db"] = fake_db

            fake_train = types.ModuleType("train")
            fake_train.train_face_model = MagicMock(return_value=None)
            sys.modules["train"] = fake_train

            fake_test = types.ModuleType("test")
            fake_test.recognize_face = MagicMock(return_value={"name": "Unknown"})
            fake_test.recognize_multiple_faces = MagicMock(return_value=[])
            sys.modules["test"] = fake_test

            fake_att = types.ModuleType("attendance")
            for fn_name in (
                "start_attendance_session", "end_attendance_session", "get_active_session",
                "mark_student_present", "mark_student_absent", "get_session_attendance",
                "get_student_attendance_history", "get_subject_attendance_stats",
                "get_daily_attendance_report", "get_low_attendance_students", "update_attendance_summary",
            ):
                setattr(fake_att, fn_name, MagicMock(return_value=False if fn_name == "end_attendance_session" else None))
            sys.modules["attendance"] = fake_att

            spec = importlib.util.spec_from_file_location("att_main", os.path.join(backend_dir, "main.py"))
            amod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(amod)

            with self.assertRaises(ValueError):
                amod.roman_to_int("9")
            with self.assertRaises(ValueError):
                amod.roman_to_int("0")
            self.assertEqual(amod.roman_to_int("iv"), 4)

            client = TestClient(amod.app)
            os.environ["ATTENDANCE_API_TOKEN"] = "unit-test-secret-token"

            # Unauthenticated write blocked, health allowed
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.post("/train", data={"section": "", "year": ""}).status_code, 401)

            headers = {"X-API-Key": "unit-test-secret-token"}
            # Half-empty section/year rejected with 400
            half = client.post("/train", data={"section": "A", "year": ""}, headers=headers)
            self.assertEqual(half.status_code, 400)

            # Invalid date format rejected with 400
            bad_date = client.get("/attendance/daily-report?date=13-12-2026", headers=headers)
            self.assertEqual(bad_date.status_code, 400)

            # Invalid threshold rejected with 422
            bad_thresh = client.get("/attendance/low-attendance?section=A&semester=7&subject_id=1&threshold=150", headers=headers)
            self.assertEqual(bad_thresh.status_code, 422)

            # end_attendance returns 400 (not 500) when session cannot be ended
            end_resp = client.post("/attendance/end-session", data={"session_id": "abc-123"}, headers=headers)
            self.assertEqual(end_resp.status_code, 400)
        finally:
            if old_token is None:
                os.environ.pop("ATTENDANCE_API_TOKEN", None)
            else:
                os.environ["ATTENDANCE_API_TOKEN"] = old_token
            sys.path.remove(backend_dir)
            for k, v in saved_modules.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    def test_career_guidance_auth_idor_and_url_sanitization(self):
        src = read_rel("Smart Career Guidance System/backend/main.py")
        self.assertNotIn('"verify_signature": False}\n', src.split("def _is_allowed_clerk_issuer")[0])
        self.assertNotIn("os.getenv('FLASK_ENV') == 'development':\n        try:\n            import jwt\n            decoded = jwt.decode(token, options={\"verify_signature\": False})", src)
        self.assertNotIn("'your-secret-key-here'", src)
        self.assertIn("issuer=issuer", src)
        self.assertIn("quiz_session.get('user_id') != user['id']", src)
        self.assertIn("sanitize_insight_urls", src)
        self.assertIn("_JWKS_CACHE", src)
        self.assertIn("app.run(debug=False", src)
        user_supa_src = read_rel("Smart Career Guidance System/backend/user_supabase.py")
        self.assertNotIn("traceback.print_exc()", user_supa_src)
        self.assertNotRegex(user_supa_src, r"\n\s*except:\s*\n")

        # Confirm /api/auth/sync has @require_auth
        sync_block = re.search(r"@app\.route\('/api/auth/sync'.*?def sync_user\(\):", src, re.S)
        self.assertIsNotNone(sync_block)
        self.assertIn("@require_auth", sync_block.group(0))

        # Confirm correct_answer is not included in /api/quiz/generate response
        gen_block = re.search(r"def generate_quiz\(\):.*?(?=\n@app\.route)", src, re.S)
        self.assertIsNotNone(gen_block)
        self.assertNotIn("'correct_answer': sq['correct_answer']", gen_block.group(0))

        # Test URL sanitizer behavior cleanly via AST extraction
        tree = ast.parse(src)
        fn_nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("_sanitize_http_url", "sanitize_insight_urls", "_is_allowed_clerk_issuer")]
        ns = {"urlparse": __import__("urllib.parse", fromlist=["urlparse"]).urlparse, "os": os}
        for fn in fn_nodes:
            exec(compile(ast.Module(body=[fn], type_ignores=[]), "<ast>", "exec"), ns)

        self.assertEqual(ns["_sanitize_http_url"]("javascript:alert(1)"), "")
        self.assertEqual(ns["_sanitize_http_url"]("data:text/html,<script>alert(1)</script>"), "")
        self.assertEqual(ns["_sanitize_http_url"]("https://developer.mozilla.org/en-US/"), "https://developer.mozilla.org/en-US/")

        self.assertFalse(ns["_is_allowed_clerk_issuer"]("https://evil.attacker.com"))
        self.assertFalse(ns["_is_allowed_clerk_issuer"]("http://content-emu-18.clerk.accounts.dev"))
        self.assertTrue(ns["_is_allowed_clerk_issuer"]("https://content-emu-18.clerk.accounts.dev"))

        verify_src = read_rel("Smart Career Guidance System/backend/verify_setup.py")
        self.assertNotIn("value[:8]", verify_src)
        self.assertNotIn("value[-8:]", verify_src)

    def test_face_engine_checksums_and_decompression_bounds(self):
        engine_src = read_rel("backend/face_engine.py")
        capture_src = read_rel("backend/capture.py")
        main_src = read_rel("backend/main.py")

        self.assertIn("_MODEL_SHA256", engine_src)
        self.assertIn("_file_sha256", engine_src)
        self.assertIn("Image.MAX_IMAGE_PIXELS = 25_000_000", engine_src)
        self.assertIn("type(exc).__name__", engine_src)
        self.assertIn("Image.MAX_IMAGE_PIXELS = 25_000_000", capture_src)
        self.assertIn("requests.get(url, timeout=10, stream=True)", capture_src)
        self.assertGreaterEqual(main_src.count("except ValueError as e:\n            raise HTTPException(status_code=400"), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
