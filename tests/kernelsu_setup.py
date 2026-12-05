#!/usr/bin/env python3
"""Exercise the builder's pinned KernelSU setup without network or compilation."""
from pathlib import Path
import re
import os
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "build.sh").read_text()
START = SCRIPT.index('if [ "${BUILD_KSU}" -eq 1 ]; then\n')
END = SCRIPT.index('\nelse', START)
BLOCK = SCRIPT[START:END] + '\nfi'
REVISION = re.search(r'KSU_REVISION="([0-9a-f]{40})"', BLOCK).group(1)


class SetupTest(unittest.TestCase):
    def run_setup(self, *, wrong_revision=False, download_error=False, setup_error=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "bin").mkdir()
            (root / "bin/git").write_text(
                '#!/bin/bash\n'
                '[ "$*" = "-C KernelSU rev-parse HEAD" ] || exit 90\n'
                '[ -f setup-complete ] || exit 91\n'
                f'echo "{"0" * 40 if wrong_revision else REVISION}"\n'
            )
            (root / "bin/curl").write_text(
                '#!/bin/bash\n'
                f'[[ "$*" == *"https://raw.githubusercontent.com/Kyura-Ground/KernelSU/{REVISION}/kernel/setup.sh" ]] || exit 92\n'
                + ('exit 93\n' if download_error else
                   "cat <<'SETUP'\n"
                   '#!/bin/bash\n'
                   f'[ "$1" = "{REVISION}" ] || exit 94\n'
                   + ('exit 95\n' if setup_error else 'touch setup-complete\n')
                   + 'SETUP\n')
            )
            for path in (root / "bin").iterdir():
                path.chmod(0o755)
            script = ('#!/bin/bash\nset -euo pipefail\n'
                      'BUILD_KSU=1\nWORKDIR="$PWD"\n'
                      'info() { :; }\nerror() { echo "$*" >&2; exit 17; }\n'
                      + BLOCK + '\ntouch reached-build\n')
            env = {**os.environ, "PATH": str(root / "bin") + ":" + os.environ["PATH"]}
            result = subprocess.run(["bash", "-c", script], cwd=root, env=env, capture_output=True, text=True)
            return result, (root / "reached-build").exists()

    def test_pinned_fork_setup_reaches_build(self):
        result, reached = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(reached)

    def test_wrong_revision_prevents_build(self):
        result, reached = self.run_setup(wrong_revision=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(reached)

    def test_download_failure_prevents_build(self):
        result, reached = self.run_setup(download_error=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(reached)

    def test_setup_failure_prevents_build(self):
        result, reached = self.run_setup(setup_error=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(reached)


if __name__ == "__main__":
    unittest.main()
