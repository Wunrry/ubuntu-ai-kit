"""用命令替身覆盖 Bash 分支，无须管理员权限、GPU 或 systemd。"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ShellFlowTests(unittest.TestCase):
    def shell(self, body, **variables):
        with tempfile.TemporaryDirectory() as directory:
            return subprocess.run(
                ["bash", "-c", 'set -euo pipefail\nsource "$ROOT/lib/common.sh"\n'
                                 'source "$ROOT/lib/install.sh"\nsource "$ROOT/lib/test.sh"\n' + body],
                env=dict(os.environ, ROOT=str(ROOT), AI_KIT_HOME=directory, **variables),
                capture_output=True, text=True, timeout=5,
            )

    def device(self, pci_output, device="auto", compute_capability=""):
        return self.shell(
            'lspci() { printf "%s\\n" "$PCI_OUTPUT"; }\n'
            'nvidia-smi() { [[ -n "$CAP" ]] && printf "%s\\n" "$CAP"; }\n'
            'select_device\nprintf "%s\\n" "$SELECTED_DEVICE"',
            PCI_OUTPUT=pci_output, DEVICE=device, CAP=compute_capability,
        )

    def test_k620_without_driver_uses_cpu(self):
        result = self.device("03:00.0 VGA compatible controller [0300]: Quadro K620 [10de:13bb]")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.endswith("cpu\n"))

    def test_unknown_nvidia_display_device_requires_driver(self):
        result = self.device("03:00.0 3D controller [0302]: NVIDIA Corporation Device [10de:ffff]")
        self.assertEqual(result.returncode, 1)
        self.assertIn("NVIDIA GPU 驱动不可用", result.stderr)

    def test_nvidia_audio_device_does_not_trigger_driver_requirement(self):
        result = self.device("03:00.1 Audio device [0403]: NVIDIA Corporation Device [10de:ffff]")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.endswith("cpu\n"))

    def test_blackwell_compute_capability_selects_cuda(self):
        result = self.device("", compute_capability="12.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.endswith("cuda\n"))

    def test_cuda_driver_version_checked_before_installation(self):
        for version, expected in (("570.124.04", 1), ("580.65.06", 0), ("580.178.04", 0)):
            with self.subTest(version=version):
                result = self.shell(
                    'nvidia-smi() { printf "%s\\n" "$DRIVER_VERSION"; }\nrequire_cuda_driver',
                    DRIVER_VERSION=version,
                )
                self.assertEqual(result.returncode, expected, result.stderr)

    def driver_install(self, pci_output, candidate="580.178.04-0ubuntu0.24.04.1",
                       dependency="nvidia-dkms-580-open (>= 580.178.04)"):
        return self.shell(
            'ensure_base() { :; }\n'
            'lspci() { printf "%s\\n" "$PCI_OUTPUT"; }\n'
            'apt-cache() {\n'
            '    case "$1 $2" in\n'
            '        "policy nvidia-driver-580-open") printf "  Candidate: %s\\n" "$CANDIDATE" ;;\n'
            '        "show nvidia-driver-580-open=$CANDIDATE") printf "Depends: %s\\n" "$DEPENDENCY" ;;\n'
            '        *) return 2 ;;\n'
            '    esac\n}\n'
            'sudo() { printf "sudo %s\\n" "$*"; }\n'
            'mokutil() { :; }\ninstall_driver',
            PCI_OUTPUT=pci_output, CANDIDATE=candidate, DEPENDENCY=dependency,
        )

    def test_rtx_50_defaults_to_r580_open_even_without_pci_name(self):
        for gpu in ("[0300]: GeForce RTX 5080 [10de:ffff]", "[0302]: NVIDIA Corporation Device [10de:2f18]"):
            with self.subTest(gpu=gpu):
                result = self.driver_install(gpu)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("sudo apt-get install -y nvidia-driver-580-open=580.178.04-0ubuntu0.24.04.1", result.stdout)
                self.assertNotIn("ubuntu-drivers install", result.stdout)

    def test_rtx_50_rejects_non_r580_or_transitional_candidate(self):
        for candidate, dependency in (("(none)", ""), ("595.99.02-1", ""),
                                      ("580.178.04-1", "nvidia-driver-595-open")):
            with self.subTest(candidate=candidate, dependency=dependency):
                result = self.driver_install("[0302]: NVIDIA Device [10de:2f18]", candidate, dependency)
                self.assertEqual(result.returncode, 1)
                self.assertIn("R580", result.stderr)
                self.assertNotIn("sudo apt-get install", result.stdout)
                self.assertNotIn("ubuntu-drivers install", result.stdout)

    def test_other_nvidia_gpus_still_use_ubuntu_driver_recommendation(self):
        for gpu in ("[0300]: Quadro K620 [10de:13bb]", "[0300]: RTX 5000 Ada Generation [10de:ffff]"):
            with self.subTest(gpu=gpu):
                result = self.driver_install(gpu)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("sudo ubuntu-drivers install", result.stdout)
                self.assertNotIn("sudo apt-get install", result.stdout)

    def test_whisper_and_yolo_samples_are_independent(self):
        for name, expected in (("whisper", "jfk.flac"), ("realtime", "jfk.flac"),
                               ("yolo", "yolo11n.pt")):
            with self.subTest(component=name):
                result = self.shell(
                    'ROOT_BIN="$KIT_HOME/envs"\n'
                    'for name in whisper yolo; do mkdir -p "$ROOT_BIN/$name/bin"; '
                    'ln -s /bin/true "$ROOT_BIN/$name/bin/python"; done\n'
                    'python_device() { SELECTED_DEVICE=cpu; }\n'
                    'fetch() { basename -- "$2"; }\n'
                    '"test_$COMPONENT"', COMPONENT=name,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)

    def test_yolo_rejects_invalid_sample_checksum_before_download(self):
        result = self.shell(
            'python_device() { SELECTED_DEVICE=cpu; }\n'
            'sha256sum() { return 1; }\n'
            'fetch() { printf "unexpected download\\n"; }\ntest_yolo',
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("YOLO 样图缺失或校验失败", result.stderr)
        self.assertNotIn("unexpected download", result.stdout)

    def test_base_rejects_removed_package_with_remaining_configuration(self):
        result = self.shell(
            'UV=/bin/true\ncommand() { return 0; }\n'
            'dpkg-query() { printf "deinstall ok config-files"; }\ntest_base',
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("libportaudio2 未安装", result.stderr)

    def test_ollama_rejects_unmanaged_service_before_download(self):
        result = self.shell(
            'ensure_base() { :; }\nselect_device() { SELECTED_DEVICE=cpu; }\n'
            'command() { return 1; }\n'
            'readlink() { printf "/opt/ubuntu-ai-kit/ollama/test/bin/ollama\\n"; }\n'
            'printf "[Service]\\n" > "$KIT_HOME/foreign.service"\n'
            'systemctl() { printf "%s\\n" "$KIT_HOME/foreign.service"; }\n'
            'fetch() { printf "unexpected download\\n"; }\ninstall_ollama',
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("工具包之外的 ollama.service", result.stderr)
        self.assertNotIn("unexpected download", result.stdout)

    def test_auto_ollama_uses_system_service_configuration(self):
        result = self.shell(
            'mkdir -p "$KIT_HOME/state"\nprintf cuda > "$KIT_HOME/state/ollama-device"\n'
            'systemctl() { printf "%s\\n" "HOME=/var/lib/ollama CUDA_VISIBLE_DEVICES=-1"; }\n'
            'select_device() { return 9; }\n'
            'python3() { printf "%s\\n" "$@"; }\ntest_ollama', DEVICE="auto",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--expected-device\ncpu\n", result.stdout)


if __name__ == "__main__":
    unittest.main()
