import os
import subprocess
import sys
import unittest


class SmokeTest(unittest.TestCase):
    def test_module_prints_a_greeting(self):
        env = {**os.environ, "PYTHONPATH": "src"}
        r = subprocess.run(
            [sys.executable, "-m", "hello"], capture_output=True, text=True, env=env
        )
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.strip())


if __name__ == "__main__":
    unittest.main()
