# -*- coding: utf-8 -*-
"""P4 打包适配单测：冻结子命令 argv / 多路复用入口分派。"""
import os, sys, tempfile, unittest
from unittest import mock
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import cli, desktop
from console_pet import __main__ as mux


class TestFrozenArgv(unittest.TestCase):
    def test_daemon_argv_source(self):
        with mock.patch.object(sys, "frozen", False, create=True):
            self.assertEqual(cli._daemon_argv(),
                             [sys.executable, "-m", "console_pet.daemon"])

    def test_daemon_argv_frozen(self):
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(cli._daemon_argv(), [sys.executable, "daemon-run"])

    def test_voxel_argv_source(self):
        with mock.patch.object(sys, "frozen", False, create=True):
            self.assertEqual(desktop._voxel_argv(),
                             [sys.executable, "-c",
                              "from console_pet.desktop import voxel_main; voxel_main()"])

    def test_voxel_argv_frozen(self):
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(desktop._voxel_argv(), [sys.executable, "voxel"])


class TestMultiplexer(unittest.TestCase):
    def test_dispatch_daemon(self):
        with mock.patch("console_pet.daemon.main") as m:
            self.assertTrue(mux._dispatch(["daemon-run"]))
            m.assert_called_once()

    def test_dispatch_voxel(self):
        with mock.patch("console_pet.desktop.voxel_main") as m:
            self.assertTrue(mux._dispatch(["voxel"]))
            m.assert_called_once()

    def test_dispatch_desktop(self):
        with mock.patch("console_pet.desktop.main") as m:
            self.assertTrue(mux._dispatch(["desktop"]))
            m.assert_called_once()

    def test_dispatch_unknown(self):
        self.assertFalse(mux._dispatch(["status"]))
        self.assertFalse(mux._dispatch([]))

    def test_desktop_entry_default(self):
        with mock.patch.object(sys, "argv", ["pf-desktop"]), \
             mock.patch("console_pet.desktop.main") as m:
            mux.desktop_entry()
            m.assert_called_once()

    def test_desktop_entry_voxel(self):
        with mock.patch.object(sys, "argv", ["pf-desktop", "voxel"]), \
             mock.patch("console_pet.desktop.voxel_main") as m:
            mux.desktop_entry()
            m.assert_called_once()


if __name__ == "__main__":
    unittest.main()
