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
            "backend/train.py",
            "backend/test.py",
            "AutoSlideX/backend/main.py",
            "AutoSlideX/backend/pptx_generator.py",
            "PaperVista/backend/main.py",
            "Smart Career Guidance System/backend/main.py",
            "Smart Career Guidance System/backend/verify_setup.py",
        ]
        for rel in files:
            py_compile.compile(os.path.join(ROOT, rel), doraise=True)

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

        # Reject non-HTTPS URLs in download_from_url
        self.assertIsNone(mod.download_from_url("http://169.254.169.254/latest/meta-data/"))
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
        self.assertNotIn('allow_origins=["*"]', src)
        self.assertIn("_require_debug_enabled()", src)
        self.assertIn("read_validated_image(", src)
        self.assertIn("security_guard_middleware", src)
        self.assertNotIn('status_code=500, detail=str(e)', src)

    def test_autoslidex_bounds_and_safe_formats(self):
        main_src = read_rel("AutoSlideX/backend/main.py")
        pptx_src = read_rel("AutoSlideX/backend/pptx_generator.py")
        self.assertNotIn('allow_origins=["*"]', main_src)
        self.assertRegex(main_src, r"num_slides:\s*int\s*=\s*Field\(.*ge=1.*le=20")
        self.assertRegex(main_src, r"slides:\s*List\[SlideContent\]\s*=\s*Field\(.*max_length=20")
        self.assertIn("max_output_tokens=2048", main_src)
        self.assertNotIn("'wmf'", pptx_src)
        self.assertIn("MAX_IMAGE_BYTES", pptx_src)

    def test_papervista_bounds_and_health_check(self):
        src = read_rel("PaperVista/backend/main.py")
        self.assertIn('Literal["MST-1", "MST-2", "End-Sem"]', src)
        self.assertNotIn("detail=f\"Failed to generate questions: {error_msg}\"", src)
        # /health must not invoke list_available_models()
        health_match = re.search(r"async def health_check\(\):.*?(?=\n@app\.|\Z)", src, re.S)
        self.assertIsNotNone(health_match)
        self.assertNotIn("list_available_models", health_match.group(0))

    def test_career_guidance_auth_idor_and_url_sanitization(self):
        src = read_rel("Smart Career Guidance System/backend/main.py")
        self.assertNotIn('"verify_signature": False}\n', src.split("def _is_allowed_clerk_issuer")[0])
        self.assertNotIn("os.getenv('FLASK_ENV') == 'development':\n        try:\n            import jwt\n            decoded = jwt.decode(token, options={\"verify_signature\": False})", src)
        self.assertNotIn("'your-secret-key-here'", src)
        self.assertIn("issuer=issuer", src)
        self.assertIn("quiz_session.get('user_id') != user['id']", src)
        self.assertIn("sanitize_insight_urls", src)
        self.assertIn("app.run(debug=False", src)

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
