import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), "utf8");

test("NEURO_CAMPUS Accounts.jsx escapes HTML in receipt generation and clears opener", () => {
  const src = read("NEURO_CAMPUS/src/components1/Accounts.jsx");
  assert.match(src, /function escapeHtml|const escapeHtml/);
  assert.match(src, /escapeHtml\(payment\.payment_id\)/);
  assert.match(src, /escapeHtml\(payment\.enrollment_number\)/);
  assert.match(src, /escapeHtml\(payment\.transaction_id/);
  assert.match(src, /printWindow\.opener\s*=\s*null/);
});

test("NEURO_CAMPUS PaymentEntryForm.jsx locks enrollmentNumber prop, validates positive amount, and forces pending status", () => {
  const src = read("NEURO_CAMPUS/src/components1/PaymentEntryForm.jsx");
  assert.match(src, /lockedEnrollment/);
  assert.match(src, /parsedAmount\s*<=\s*0/);
  assert.match(src, /status:\s*"pending"/);
  assert.doesNotMatch(src, /status:\s*formData\.status/);
});

test("NEURO_CAMPUS StudentPanel.jsx enforces matching student session", () => {
  const src = read("NEURO_CAMPUS/src/components1/StudentPanel.jsx");
  assert.match(src, /sessionStorage\.getItem\("student"\)/);
  assert.match(src, /parsed\.enrollment_number\s*===\s*enrollmentNumber/);
  assert.match(src, /<Navigate\s+to="\/student"\s+replace\s*\/>/);
});

test("NEURO_CAMPUS student & teacher auth never store plaintext passwords in browser storage", () => {
  const studentsLogin = read("NEURO_CAMPUS/src/pages/StudentsLogin.jsx");
  const drawer = read("NEURO_CAMPUS/src/components/RoleSignInDrawer.jsx");
  const teacherSupa = read("NEURO_CAMPUS/src/teacher/lib/supabase.ts");
  const teachersLogin = read("NEURO_CAMPUS/src/pages/TeachersLogin.jsx");

  assert.match(studentsLogin, /<Navigate\s+to="\/"/);
  assert.doesNotMatch(studentsLogin, /localStorage\.setItem|sessionStorage\.setItem/);
  assert.match(drawer, /trimmedNew\.length\s*<\s*6/);
  assert.match(drawer, /password:\s*_removed/);
  assert.doesNotMatch(teacherSupa, /salary:\s*teacherData\.salary/);
  assert.match(teacherSupa, /must_reset:\s*Boolean\(authData\.must_reset\)/);
  assert.match(teachersLogin, /getCurrentTeacher\(\)\?\.must_reset/);
});

test("NEURO_CAMPUS supabaseClient.js does not log anon key or run startup queries", () => {
  const src = read("NEURO_CAMPUS/src/supabaseClient.js");
  assert.doesNotMatch(src, /console\.log/);
  assert.doesNotMatch(src, /\.from\("teachers"\)/);
});

test("NEURO_CAMPUS spark-badge.html validates event.source and defines params", () => {
  const src = read("NEURO_CAMPUS/public/spark-badge.html");
  assert.match(src, /event\.source\s*!==\s*window\.parent/);
  assert.match(src, /const params\s*=\s*new URLSearchParams/);
});

test("NEURO_CAMPUS vercel.json configures baseline security headers", () => {
  const cfg = JSON.parse(read("NEURO_CAMPUS/vercel.json"));
  assert.ok(Array.isArray(cfg.headers) && cfg.headers.length > 0);
  const keys = new Set(cfg.headers[0].headers.map((h) => h.key));
  for (const required of ["X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Content-Security-Policy"]) {
    assert.ok(keys.has(required), `Missing header: ${required}`);
  }
});

test("PaperVista ExamPaperGenerator.jsx escapes HTML before document.write", () => {
  const src = read("PaperVista/frontend/src/components/ExamPaperGenerator.jsx");
  assert.match(src, /const escapeHtml/);
  assert.match(src, /escapeHtml\(formData\.courseCode\)/);
  assert.match(src, /escapeHtml\(part\.text\)/);
  assert.match(src, /printWindow\.opener\s*=\s*null/);
});

test("Smart Career Guidance System ResultPage.jsx validates URLs against http/https", () => {
  const src = read("Smart Career Guidance System/frontend/src/components/ResultPage.jsx");
  assert.match(src, /const safeHttpUrl/);
  assert.match(src, /parsed\.protocol\s*===\s*'http:'\s*\|\|\s*parsed\.protocol\s*===\s*'https:'/);
  assert.match(src, /href=\{safeHttpUrl\(/);
});

test("Smart Career Guidance System App.jsx sends Bearer token on /api/auth/sync", () => {
  const src = read("Smart Career Guidance System/frontend/src/App.jsx");
  assert.match(src, /'Authorization':\s*`Bearer \$\{token\}`/);
});

test("All .gitignore files exclude .env and .env.example files contain placeholders only", () => {
  for (const gi of [
    ".gitignore",
    "NEURO_CAMPUS/.gitignore",
    "Resume Gen/.gitignore",
    "AutoSlideX/frontend/.gitignore",
    "PaperVista/frontend/.gitignore",
    "Smart Career Guidance System/frontend/.gitignore",
  ]) {
    const content = read(gi);
    assert.match(content, /^\.env$/m, `${gi} missing .env rule`);
  }

  for (const ex of [
    "NEURO_CAMPUS/.env.example",
    "backend/.env.example",
    "AutoSlideX/backend/.env.example",
    "AutoSlideX/frontend/.env.example",
    "PaperVista/backend/.env.example",
    "PaperVista/frontend/.env.example",
    "Kardivo/backend/.env.example",
    "Kardivo/frontend/.env.example",
    "Smart Career Guidance System/backend/.env.example",
    "Smart Career Guidance System/frontend/.env.example",
  ]) {
    const content = read(ex);
    assert.doesNotMatch(content, /eyJ[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{20,}|sk_(test|live)_[A-Za-z0-9]{10,}/, `${ex} contains real secret pattern`);
  }

  const careerFrontendEnvPath = path.join(ROOT, "Smart Career Guidance System/frontend/.env");
  if (fs.existsSync(careerFrontendEnvPath)) {
    const feEnv = fs.readFileSync(careerFrontendEnvPath, "utf8");
    assert.doesNotMatch(feEnv, /^(CLERK_SECRET_KEY|GEMINI_API_KEY|SECRET_KEY|SUPABASE_SERVICE_KEY)=/m);
  }
});

test("NEURO_CAMPUS FaceAdminPanel.jsx requires Clerk authentication, passes getToken, and limits PII display", () => {
  const faceAdmin = read("NEURO_CAMPUS/src/face-admin/FaceAdminPanel.jsx");
  const teacherFace = read("NEURO_CAMPUS/src/face-admin/TeacherFaceAdmin.jsx");
  const studentFace = read("NEURO_CAMPUS/src/face-admin/StudentFaceAdmin.jsx");

  assert.match(faceAdmin, /useAuth/);
  assert.match(faceAdmin, /<SignIn\b/);
  assert.match(faceAdmin, /!isSignedIn/);
  assert.match(faceAdmin, /getToken=\{getToken\}/);
  assert.match(studentFace, /buildApiHeaders/);
  assert.match(teacherFace, /buildApiHeaders/);
  assert.doesNotMatch(teacherFace, /teacher\.salary/);
  assert.match(teacherFace, /if\s*\(\s*!response\.ok\s*\)/);
  assert.match(studentFace, /if\s*\(\s*!response\.ok\s*\)/);
});

test("NEURO_CAMPUS dead code files are removed and RoleSignInDrawer fetches demo credentials dynamically without hardcoded passwords", () => {
  assert.equal(fs.existsSync(path.join(ROOT, "NEURO_CAMPUS/src/components1/Attendance.jsx")), false);
  assert.equal(fs.existsSync(path.join(ROOT, "NEURO_CAMPUS/src/pages/AdminLogin.jsx")), false);

  const drawer = read("NEURO_CAMPUS/src/components/RoleSignInDrawer.jsx");
  assert.match(drawer, /fetchRandomDemoFromDb/);
  assert.doesNotMatch(drawer, /Yugyug@123|123@123/);

  const adminPanel = read("NEURO_CAMPUS/src/components/AdminPanel.jsx");
  assert.match(adminPanel, /isAuthorizedAdmin/);

  const kardivoHero = read("Kardivo/frontend/src/component/hero.jsx");
  assert.match(kardivoHero, /w\.opener\s*=\s*null/);
});

test("NEURO_CAMPUS Admin Guest Mode redacts plaintext passwords in TeachersTable and StudentsTable", () => {
  const teachersTable = read("NEURO_CAMPUS/src/components/TeachersTable.jsx");
  const studentsTable = read("NEURO_CAMPUS/src/components/StudentsTable.jsx");

  assert.match(teachersTable, /readOnly\s*\?\s*"teacher_id, must_reset, created_at"\s*:\s*"\*"/);
  assert.match(teachersTable, /readOnly\s*\?\s*"•••••••• \(Hidden\)"/);
  assert.match(studentsTable, /readOnly\s*\?\s*"enrollment_number, must_reset, created_at"\s*:\s*"\*"/);
  assert.match(studentsTable, /readOnly\s*\?\s*"•••••••• \(Hidden\)"/);
});

test("NEURO_CAMPUS AttendancePage.tsx uses activeSessionRef inside polling interval", () => {
  const src = read("NEURO_CAMPUS/src/teacher/AttendancePage.tsx");
  assert.match(src, /const activeSessionRef = useRef/);
  assert.match(src, /activeSessionRef\.current\s*=\s*result\.session/);
  assert.match(src, /&&\s*activeSessionRef\.current\)/);
});
