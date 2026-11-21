"""验证无法在本机运行的 Isaac Sim 硬件分支，不代替真实 RTX 运行测试。"""
import subprocess
import unittest
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

from check_isaacsim import inspect

Disk = namedtuple("Disk", "total used free")


class IsaacPreflightTests(unittest.TestCase):
    def check(self, gpu, *, data_free=200, home_free=200, ram_gib=64):
        result = subprocess.CompletedProcess([], 0, stdout=gpu + "\n", stderr="")
        data_dir = Path("/mnt/ai-data")

        def disk_usage(path):
            free = data_free if path == data_dir else home_free
            return Disk(500 * 1024**3, 0, free * 1024**3)

        with patch("check_isaacsim.subprocess.run", return_value=result), \
             patch("check_isaacsim.shutil.disk_usage", side_effect=disk_usage), \
             patch("check_isaacsim.Path.read_text", return_value=f"MemTotal: {ram_gib * 1024**2} kB\n"), \
             patch("check_isaacsim.platform.machine", return_value="x86_64"):
            return inspect(data_dir)

    def test_laptop_12gb_can_continue_with_warning(self):
        gpu = "NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12227, 580.178.04"
        report = self.check(gpu, ram_gib=31)
        self.assertEqual(report["status"], "preflight_passed_with_warnings")
        self.assertFalse(report["errors"])
        self.assertIn("16 GB", report["warnings"][0])
        self.assertEqual(report["gpus"][0]["vram_mib"], 12227)

    def test_r595_driver_warns_even_when_vram_meets_minimum(self):
        gpu = "NVIDIA GeForce RTX 5080 Laptop GPU, 16376, 595.99.02"
        report = self.check(gpu)
        self.assertEqual(report["status"], "preflight_passed_with_warnings")
        self.assertFalse(report["errors"])
        self.assertIn("nvidia-driver-580-open", report["warnings"][0])

    def test_k620_remains_blocked(self):
        self.assertEqual(self.check("Quadro K620, 2048, 580.178.04")["status"], "blocked")

    def test_unknown_vram_warns_and_invalid_driver_blocks(self):
        gpu = "NVIDIA GeForce RTX 5070 Ti Laptop GPU, [N/A], 580.178.04"
        self.assertEqual(self.check(gpu)["status"], "preflight_passed_with_warnings")
        bad_driver = "NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12227, [N/A]"
        self.assertEqual(self.check(bad_driver)["status"], "blocked")

    def test_supported_rtx_16gb(self):
        self.assertEqual(self.check("NVIDIA GeForce RTX 4080, 16376, 580.178.04")["status"], "preflight_passed")

    def test_old_driver_remains_blocked(self):
        self.assertEqual(self.check("NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12227, 570.124.04")["status"], "blocked")

    def test_insufficient_system_memory_remains_blocked(self):
        gpu = "NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12227, 580.178.04"
        self.assertEqual(self.check(gpu, ram_gib=16)["status"], "blocked")

    def test_insufficient_target_space_blocks_even_with_room_in_home(self):
        gpu = "NVIDIA GeForce RTX 4080, 16376, 580.178.04"
        report = self.check(gpu, data_free=20, home_free=200)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["data_free_gib"], 20)

    def test_insufficient_home_space_warns_when_target_has_room(self):
        gpu = "NVIDIA GeForce RTX 4080, 16376, 580.178.04"
        report = self.check(gpu, data_free=200, home_free=20)
        self.assertEqual(report["status"], "preflight_passed_with_warnings")
        self.assertTrue(report["warnings"])


if __name__ == "__main__":
    unittest.main()
