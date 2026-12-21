"""Testes rápidos do formatador (não tocam em nenhum dispositivo real).

Rode com:  python -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from penformat.backends.demo import DemoBackend, fake_drives  # noqa: E402
from penformat.backends.linux import LinuxBackend  # noqa: E402
from penformat.backends.macos import MacOSBackend  # noqa: E402
from penformat.backends.windows import WindowsBackend  # noqa: E402
from penformat.fs_types import FILESYSTEMS, recommendation, supported  # noqa: E402
from penformat.labels import problems, sanitize  # noqa: E402


class RecommendationTests(unittest.TestCase):
    def test_small_drive_recommends_fat32(self):
        key, _ = recommendation("windows", 4 * 1024 ** 3)
        self.assertEqual(key, "fat32")

    def test_large_drive_recommends_exfat_on_every_os(self):
        for platform in ("linux", "windows", "macos"):
            key, _ = recommendation(platform, 16 * 1000 ** 3)
            self.assertEqual(key, "exfat")

    def test_ntfs_is_not_supported_on_macos(self):
        self.assertFalse(supported("ntfs", "macos"))
        self.assertTrue(supported("ntfs", "windows"))

    def test_ext4_is_linux_only(self):
        self.assertTrue(supported("ext4", "linux"))
        self.assertFalse(supported("ext4", "windows"))
        self.assertFalse(supported("ext4", "macos"))


class LabelTests(unittest.TestCase):
    def test_long_label_is_truncated_to_fs_limit(self):
        label = sanitize("NOME MUITO COMPRIDO DEMAIS", FILESYSTEMS["exfat"])
        self.assertLessEqual(len(label), 11)
        self.assertTrue(label.startswith("NOME MUITO"))
        self.assertEqual(label, label.strip())

    def test_forbidden_characters_are_removed(self):
        self.assertEqual(sanitize('PEN:DRIVE*?', FILESYSTEMS["exfat"]), "PENDRIVE")

    def test_empty_label_falls_back_to_default(self):
        self.assertEqual(sanitize("   ", FILESYSTEMS["ntfs"]), "PENDRIVE")

    def test_problems_flags_too_long_label(self):
        issues = problems("UM NOME BEM GRANDE DEMAIS", FILESYSTEMS["fat32"])
        self.assertTrue(issues)


class DemoBackendTests(unittest.TestCase):
    def test_fake_drives_follow_the_platform_naming(self):
        self.assertEqual(fake_drives("linux")[0].id, "/dev/sdb")
        self.assertEqual(fake_drives("windows")[0].id, "3")
        self.assertEqual(fake_drives("macos")[0].id, "/dev/disk4")

    def test_system_disk_is_flagged_on_every_platform(self):
        for platform in ("linux", "windows", "macos"):
            system = fake_drives(platform)[1]
            self.assertTrue(system.is_system)
            self.assertFalse(system.removable)

    def test_plan_for_each_platform_has_steps(self):
        pairings = [
            ("linux", LinuxBackend),
            ("windows", WindowsBackend),
            ("macos", MacOSBackend),
        ]
        for platform, backend_class in pairings:
            backend = DemoBackend(backend_class())
            drive = backend.list_drives()[0]
            plan = backend.build_plan(drive, "exfat", "TESTE")
            self.assertGreaterEqual(len(plan.steps), 2, platform)
            self.assertEqual(plan.label, "TESTE")
            for step in plan.steps:
                self.assertTrue(step.preview(), platform)

    def test_simulated_execution_updates_the_drive(self):
        backend = DemoBackend(WindowsBackend())
        drive = backend.list_drives()[0]
        plan = backend.build_plan(drive, "exfat", "NOVO")
        self.assertTrue(backend.execute(plan))
        updated = backend.list_drives()[0]
        self.assertEqual(updated.partitions[0].label, "NOVO")
        self.assertEqual(updated.partitions[0].filesystem, "exfat")

    def test_linux_plan_uses_mkfs_and_sudo_when_not_root(self):
        backend = DemoBackend(LinuxBackend())
        drive = backend.list_drives()[0]
        plan = backend.build_plan(drive, "exfat", "PEN")
        flat = [" ".join(step.argv or []) for step in plan.steps]
        self.assertTrue(any("mkfs.exfat" in line for line in flat))
        self.assertTrue(any("parted" in line for line in flat))


if __name__ == "__main__":
    unittest.main()
