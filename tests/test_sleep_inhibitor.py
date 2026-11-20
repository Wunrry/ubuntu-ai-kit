"""Validate installer sleep-lock lifetime without changing system power policy."""
import os
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r'''
set -Eeuo pipefail
source "$ROOT/lib/power.sh"
log() { printf '%s\n' "$*"; }
systemd-inhibit() { :; }
sudo() {
    printf 'requested\n' >> "$TRACE"
    [[ "$1 $2 $3" == '-n -- systemd-inhibit' && " $* " == *' --what=sleep:idle --mode=block '* ]] || return 42
    [[ ! -e /proc/self/fd/9 ]] || return 43
    [[ "$BEHAVIOR" != denied ]] || return 1
    printf 'ready\n'
    IFS= read -r _ || true
    printf 'released\n' >> "$TRACE"
}
trap stop_sleep_inhibitor EXIT
trap 'exit 143' TERM
# Production holds fd 9 for flock. The helper must not retain it.
exec 9>"$TRACE.lock"
start_sleep_inhibitor
printf 'installer running\n'
case "$BEHAVIOR" in
    failure) exit 27 ;;
    interrupt) kill -TERM "$$" ;;
    killed) kill -KILL "$$" ;;
esac
'''


class SleepInhibitorTests(unittest.TestCase):
    def run_guard(self, behavior, enabled="1", prefix=""):
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace"
            env = dict(os.environ, ROOT=str(ROOT), TRACE=str(trace),
                       BEHAVIOR=behavior, AI_KIT_KEEP_AWAKE=enabled)
            result = subprocess.run(["bash", "-c", prefix + SCRIPT], env=env,
                                    capture_output=True, text=True, timeout=8)
            return result, trace.read_text().splitlines() if trace.exists() else []

    def test_pipe_closes_on_success_failure_and_signal(self):
        for behavior, status in (("success", 0), ("failure", 27), ("interrupt", 143),
                                 ("killed", -signal.SIGKILL)):
            with self.subTest(behavior=behavior):
                result, trace = self.run_guard(behavior)
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertIn("已临时阻止自动休眠", result.stdout)
                self.assertIn("installer running", result.stdout)
                self.assertEqual(trace, ["requested", "released"])

    def test_policy_denial_warns_and_keeps_install_running(self):
        result, trace = self.run_guard("denied")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("无法启用临时防休眠", result.stdout)
        self.assertIn("installer running", result.stdout)
        self.assertEqual(trace, ["requested"])

    def test_missing_systemd_inhibit_warns_without_requesting_sudo(self):
        result, trace = self.run_guard("success", prefix='command() { return 1; }\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("无法启用临时防休眠", result.stdout)
        self.assertFalse(trace)

    def test_explicit_opt_out_does_not_request_sudo(self):
        result, trace = self.run_guard("success", enabled="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("跳过防休眠", result.stdout)
        self.assertFalse(trace)


if __name__ == "__main__":
    unittest.main()
