"""验证无法在本机运行的 Isaac Sim 硬件分支，不代替真实 RTX 运行测试。"""
import subprocess
import unittest
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

from check_isaacsim import inspect

Disk = namedtuple("Disk", "total used free")


class IsaacPreflightTests(unittest.TestCase):
    def check(self, gpu, experimental=False, data_free=200, home_free=200):
        result = subprocess.CompletedProcess([], 0, stdout=gpu + "\n", stderr="")
        data_dir = Path("/mnt/ai-data")
        def disk_usage(path):
            free = data_free if path == data_dir else home_free
            return Disk(500 * 1024**3, 0, free * 1024**3)

        with patch("check_isaacsim.subprocess.run", return_value=result), \
             patch("check_isaacsim.shutil.disk_usage", side_effect=disk_usage), \
             patch("check_isaacsim.Path.read_text", return_value="MemTotal:       67108864 kB\n"), \
             patch("check_isaacsim.platform.machine", return_value="x86_64"):
            return inspect(experimental, data_dir)

    def test_laptop_12gb_requires_explicit_experimental(self):
        gpu = "NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12227, 580.178.04"
        self.assertEqual(self.check(gpu)["status"], "blocked")
        self.assertEqual(self.check(gpu, experimental=True)["status"], "experimental")

    def test_k620_cannot_bypass_with_experimental(self):
        self.assertEqual(self.check("Quadro K620, 2048, 580.178.04", experimental=True)["status"], "blocked")

    def test_supported_rtx_16gb(self):
        self.assertEqual(self.check("NVIDIA GeForce RTX 4080, 16376, 580.178.04")["status"], "preflight_passed")

    def test_old_driver_cannot_bypass_with_experimental(self):
        self.assertEqual(self.check("NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12227, 570.124.04", True)["status"], "blocked")

    def test_insufficient_target_space_blocks_even_with_room_in_home(self):
        gpu = "NVIDIA GeForce RTX 4080, 16376, 580.178.04"
        report = self.check(gpu, data_free=20, home_free=200)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["data_free_gib"], 20)

    def test_insufficient_home_space_warns_when_target_has_room(self):
        gpu = "NVIDIA GeForce RTX 4080, 16376, 580.178.04"
        report = self.check(gpu, data_free=200, home_free=20)
        self.assertEqual(report["status"], "preflight_passed")
        self.assertTrue(report["warnings"])


if __name__ == "__main__":
    unittest.main()
