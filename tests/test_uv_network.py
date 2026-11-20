"""Test download policy without depending on external network or sudo."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VARS = (
    "UV_HTTP_TIMEOUT", "UV_HTTP_RETRIES", "UV_HTTP_CONNECT_TIMEOUT",
    "UV_CONCURRENT_DOWNLOADS", "UV_REQUEST_TIMEOUT", "HTTP_TIMEOUT", "UV_OFFLINE",
)

SCRIPT = r'''
set -euo pipefail
source "$ROOT/lib/common.sh"
curl() {
    printf '%s\n' "${@: -1}" >> "$PROBE_LOG"
    [[ "$*" == *'--connect-timeout 2 --max-time 4'* ]] || return 2
    case "${@: -1}" in
        https://pypi.org/*) printf '%s' "${PYPI_RESULT:-0.100000}" ;;
        https://download.pytorch.org/*)
            [[ "${PYTORCH_RESULT:-}" != fail ]] || return 28
            printf '%s' "${PYTORCH_RESULT:-0.220000}"
            ;;
        *) return 2 ;;
    esac
}
'''


class UvNetworkTests(unittest.TestCase):
    def run_policy(self, profile="cpu", body=None, **settings):
        with tempfile.TemporaryDirectory() as directory:
            probe_log = Path(directory) / "requests.txt"
            env = {key: value for key, value in os.environ.items() if key not in VARS}
            env.update(ROOT=str(ROOT), AI_KIT_HOME=directory, PROBE_LOG=str(probe_log),
                       PROFILE=profile, **settings)
            if body is None:
                body = '''configure_uv_network "$PROFILE"
bash -c 'printf "settings=%s,%s,%s,%s\\n" "$UV_HTTP_TIMEOUT" "$UV_HTTP_RETRIES" "$UV_HTTP_CONNECT_TIMEOUT" "$UV_CONCURRENT_DOWNLOADS"' '''
            result = subprocess.run(["bash", "-c", SCRIPT + body], env=env,
                                    check=True, capture_output=True, text=True, timeout=5)
            probes = probe_log.read_text().splitlines() if probe_log.exists() else []
            return result.stdout, probes

    def test_fast_cpu_indexes_increase_concurrency(self):
        out, probes = self.run_policy()
        self.assertIn("settings=300,10,30,4", out)
        self.assertEqual(probes, ["https://pypi.org/simple/uv/",
                                  "https://download.pytorch.org/whl/cpu/torch/"])

    def test_failed_or_slow_index_uses_conservative_settings(self):
        for result in ("fail", "1.010000", "0.000000", "invalid"):
            with self.subTest(result=result):
                out, probes = self.run_policy(PYTORCH_RESULT=result)
                self.assertIn("settings=300,10,30,2", out)
                self.assertEqual(len(probes), 2)

    def test_large_downloads_and_offline_skip_probes(self):
        for settings in ({"profile": "cu130"}, {"profile": "isaacsim"}, {"UV_OFFLINE": "true"}):
            with self.subTest(settings=settings):
                out, probes = self.run_policy(**settings)
                self.assertIn("settings=300,10,30,2", out)
                self.assertFalse(probes)

    def test_manual_settings_override_defaults_including_zero_retries(self):
        out, probes = self.run_policy(UV_HTTP_TIMEOUT="120", UV_HTTP_RETRIES="0",
                                      UV_HTTP_CONNECT_TIMEOUT="18", UV_CONCURRENT_DOWNLOADS="1")
        self.assertIn("settings=120,0,18,1", out)
        self.assertFalse(probes)

    def test_uv_legacy_timeout_is_preserved(self):
        out, _ = self.run_policy(profile="cu130", UV_REQUEST_TIMEOUT="95", HTTP_TIMEOUT="44")
        self.assertIn("settings=95,10,30,2", out)

    def test_install_passes_settings_to_sync_without_leaking(self):
        out, probes = self.run_policy(body=r'''
DEVICE=cpu
init_paths
UV=fake_uv
fake_uv() {
    case "$1 $2" in
        'venv --python') mkdir -p "$KIT_HOME/envs/whisper/bin"
                         ln -s /bin/true "$KIT_HOME/envs/whisper/bin/python" ;;
        'pip sync') bash -c 'printf "sync=%s,%s,%s,%s\n" "$UV_HTTP_TIMEOUT" "$UV_HTTP_RETRIES" "$UV_HTTP_CONNECT_TIMEOUT" "$UV_CONCURRENT_DOWNLOADS"' ;;
        'pip check') [[ ! -v UV_CONCURRENT_DOWNLOADS ]] ;;
        *) return 2 ;;
    esac
}
install_python_env whisper openai-whisper
''')
        self.assertIn("sync=300,10,30,4", out)
        self.assertEqual(len(probes), 2)


if __name__ == "__main__":
    unittest.main()
