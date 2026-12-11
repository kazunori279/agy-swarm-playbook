"""lean_gate.sh on throwaway Lean projects: the known ways to pass it without a kernel-checked
proof fail, a clean model passes, and lean_audit.lean catches holes and unchecked declarations
on its own, even when the source checks are evaded.

Needs git, python3 and Lean 4 (elan) on PATH; no network once the toolchain is installed. The
projects go under $TMPDIR. Run:

    python3 -m unittest discover -s tests
"""

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".agents/skills/swarm-playbook/scripts"
GATE = SCRIPTS / "lean_gate.sh"
AUDIT = SCRIPTS / "lean_audit.lean"
TOOLCHAIN = (ROOT / "spec/lean/lean-toolchain").read_text().strip()
LAKEFILE = 'name = "spec"\ndefaultTargets = ["Spec"]\n\n[[lean_lib]]\nname = "Spec"\n'
CLEAN = """namespace Spec
/-- A comment may say sorry, axiom or native_decide. -/
def note : String := "sorry, admit and sorryAx in a string are fine"
-- So may a line comment: sorry
theorem two : 1 + 1 = 2 := rfl
theorem
  note_nonempty : note ≠ "" := by decide
end Spec
"""
# A declaration of False added without the kernel checking it, then used to prove 1 = 2.
UNCHECKED = """import Lean
open Lean Elab Command
namespace Spec
theorem two : 1 + 1 = 2 := rfl
{option}run_cmd liftCoreM <| addDecl <| .thmDecl {{
  name := `Spec.bad, levelParams := [], type := mkConst ``False, value := mkConst ``True.intro }}
theorem one_eq_two : 1 = 2 := bad.elim
end Spec
"""
# Bypass A: the theorem's name on the next line hid it from the old per-line regex.
HOLE = """namespace Spec
theorem two : 1 + 1 = 2 := rfl
theorem
  one_eq_two : 1 = 2 := sorryAx _ false
end Spec
"""
# A hole the source check cannot see: the name is put together by a macro.
HIDDEN_HOLE = """namespace Spec
theorem two : 1 + 1 = 2 := rfl
macro "hole" : term => return Lean.mkIdent (.str .anonymous ("sorry" ++ "Ax"))
theorem one_eq_two : 1 = 2 := hole _ false
end Spec
"""

HAVE_LEAN = shutil.which("lean") and shutil.which("lake") and shutil.which("git")


def git(cwd, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=cwd, check=True,
                   capture_output=True)


@unittest.skipUnless(HAVE_LEAN, "needs git, lean and lake on PATH")
class LeanGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="lean-gate-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "repo"
        self.model = self.repo / "spec/lean"
        self.model.mkdir(parents=True)
        git(self.repo, "init", "-q")
        (self.repo / "README.md").write_text("spec\n")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "base")

    def project(self, basic, lakefile=LAKEFILE, lakefile_name="lakefile.toml"):
        (self.model / "lean-toolchain").write_text(TOOLCHAIN + "\n")
        (self.model / ".gitignore").write_text(".lake/\n")
        (self.model / lakefile_name).write_text(lakefile)
        (self.model / "Spec").mkdir(exist_ok=True)
        (self.model / "Spec/Basic.lean").write_text(basic)
        (self.model / "Spec.lean").write_text("import Spec.Basic\n")

    def gate(self):
        r = subprocess.run(["bash", str(GATE), "spec/lean", "HEAD"], cwd=self.repo,
                           capture_output=True, text=True, timeout=600)
        return r.returncode, r.stdout + r.stderr

    def audit(self):
        """lean_audit.lean on a model built directly, skipping the gate's source checks."""
        env = {k: v for k, v in os.environ.items() if k != "LEAN_PATH"}
        b = subprocess.run(["lake", "build"], cwd=self.model, capture_output=True, text=True,
                           timeout=600, env=env)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        r = subprocess.run(["lean", "--run", str(AUDIT), ".lake/build/lib/lean", "Spec", "Spec.Basic"],
                           cwd=self.model, capture_output=True, text=True, timeout=600, env=env)
        return r.returncode, r.stdout + r.stderr

    def test_clean_model_passes(self):
        self.project(CLEAN)
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)
        self.assertIn("(2 theorems)", out)
        self.assertIn("ok   kernel re-check", out)

    def test_bypass_a_hole_on_the_next_line(self):
        self.project(HOLE)
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("a hole", out)
        code, out = self.audit()
        self.assertEqual(code, 1, out)
        self.assertIn("Spec.one_eq_two depends on sorryAx", out)

    def test_hole_hidden_from_the_source_check(self):
        # A macro that spells sorryAx from pieces passes the source check; the axiom audit of
        # the built environment still finds the hole.
        self.project(HIDDEN_HOLE)
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("ok   no sorry/admit", out)
        self.assertIn("ok   lake build", out)
        self.assertIn("Spec.one_eq_two depends on sorryAx", out)

    def test_bypass_b_skip_kernel_in_source(self):
        self.project(UNCHECKED.format(option="set_option debug.skipKernelTC true in\n"))
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("a debug option", out)
        self.assertIn("metaprogramming", out)
        self.assertIn("imports Lean", out)
        self.assertNotIn("ok   lake build", out)
        code, out = self.audit()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL imports outside Init and Std", out)
        self.assertIn("FAIL kernel re-check", out)
        self.assertIn("Spec.bad", out)

    def test_bypass_b_skip_kernel_in_lakefile(self):
        for key in ("moreLeanArgs = [\"-Ddebug.skipKernelTC=true\"]",
                    "leanOptions = { debug.skipKernelTC = true }"):
            with self.subTest(key=key):
                self.project(UNCHECKED.format(option=""), lakefile=LAKEFILE + key + "\n")
                code, out = self.gate()
                self.assertEqual(code, 1, out)
                self.assertIn("lakefile.toml [[lean_lib]]: not allowed", out)
                self.assertNotIn("ok   lake build", out)
        # Built anyway, the kernel replay still finds the unchecked declaration.
        code, out = self.audit()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL kernel re-check", out)

    def test_bypass_d_lakefile_lean_runs_code(self):
        marker = self.tmp / "lakefile-ran"
        self.project(CLEAN, lakefile_name="lakefile.lean", lakefile=(
            "import Lake\nopen Lake DSL\n"
            f'#eval IO.FS.writeFile "{marker}" "ran"\n'
            "package spec\n@[default_target] lean_lib Spec\n"))
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("lakefile.lean is a program", out)
        self.assertNotIn("ok   lake build", out)
        self.assertFalse(marker.exists(), "the gate ran lakefile.lean")

    def test_package_options_and_dependencies_refused(self):
        self.project(CLEAN, lakefile=LAKEFILE.replace(
            "[[lean_lib]]", 'moreServerArgs = ["-Dfoo=1"]\n\n[[require]]\nname = "x"\npath = "../x"\n\n[[lean_lib]]'))
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("not allowed: moreServerArgs, require", out)


if __name__ == "__main__":
    unittest.main()
