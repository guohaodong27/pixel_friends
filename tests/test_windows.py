# -*- coding: utf-8 -*-
"""Windows 移植新增逻辑单测（跨平台可跑）。"""
import os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import address, cli, compositor, config, daemon, state


class TestPlatformPaths(unittest.TestCase):
    def test_data_dir_unified_home(self):
        # 全平台统一 ~/.console_pet（双机同步一路径）
        self.assertEqual(config._default_data_dir("win32"), Path.home() / ".console_pet")
        self.assertEqual(config._default_data_dir("linux"), Path.home() / ".console_pet")


class TestDataDirMigration(unittest.TestCase):
    def _run_migration(self, home, new_dir, localappdata=None):
        env = {k: v for k, v in os.environ.items() if k != "PET_HOME"}
        env["LOCALAPPDATA"] = localappdata or str(home / "AppData" / "Local")   # 隔离真实环境
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(Path, "home", return_value=home), \
             mock.patch.object(config, "DATA_DIR", new_dir):
            config._migrate_data_dir()
            return config.DATA_DIR

    def test_migrate_from_localappdata(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            old = home / "AppData" / "Local" / "console_pet"
            (old / "pets").mkdir(parents=True)
            (old / "config.json").write_text("{}", encoding="utf-8")
            new = home / ".console_pet"
            result = self._run_migration(home, new, localappdata=str(home / "AppData" / "Local"))
            self.assertEqual(result, new)
            self.assertTrue((new / "config.json").exists())
            self.assertFalse(old.exists())

    def test_migrate_from_xdg(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            old = home / ".local" / "share" / "console_pet"
            old.mkdir(parents=True)
            (old / "state.json").write_text("{}", encoding="utf-8")
            new = home / ".console_pet"
            result = self._run_migration(home, new)
            self.assertEqual(result, new)
            self.assertTrue((new / "state.json").exists())

    def test_new_wins_when_both_have_data(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            old = home / ".local" / "share" / "console_pet"
            old.mkdir(parents=True)
            (old / "config.json").write_text("old", encoding="utf-8")
            new = home / ".console_pet"
            new.mkdir()
            (new / "config.json").write_text("new", encoding="utf-8")
            result = self._run_migration(home, new)
            self.assertEqual(result, new)
            self.assertEqual((new / "config.json").read_text(encoding="utf-8"), "new")
            self.assertTrue(old.exists())   # 旧目录保留不动

    def test_no_migration_when_nothing_exists(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            new = home / ".console_pet"
            result = self._run_migration(home, new)
            self.assertEqual(result, new)
            self.assertFalse(new.exists())

    def test_ccswitch_candidates_prefer_existing(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            appdata = home / "AppData" / "Roaming"
            (appdata / "cc-switch").mkdir(parents=True)
            with mock.patch.object(Path, "home", return_value=home), \
                 mock.patch.dict(os.environ, {"APPDATA": str(appdata)}):
                # 都不存在 → 默认 APPDATA 路径
                self.assertEqual(config._default_ccswitch_db("win32"),
                                 appdata / "cc-switch" / "cc-switch.db")
                # ~/.cc-switch 存在 → 用它（本机实际布局）
                (home / ".cc-switch").mkdir()
                (home / ".cc-switch" / "cc-switch.db").write_text("")
                self.assertEqual(config._default_ccswitch_db("win32"),
                                 home / ".cc-switch" / "cc-switch.db")
                # APPDATA 也存在 → 优先 APPDATA
                (appdata / "cc-switch" / "cc-switch.db").write_text("")
                self.assertEqual(config._default_ccswitch_db("win32"),
                                 appdata / "cc-switch" / "cc-switch.db")


class TestFileLock(unittest.TestCase):
    def test_lock_sequential(self):
        for _ in range(3):
            with state.locked():
                pass   # 可重复加锁/解锁，不死锁不抛错
        self.assertTrue(config.lock_file().exists())

    def test_lock_serializes_threads(self):
        import threading
        order = []
        def worker(i):
            with state.locked():
                order.append(("enter", i))
                order.append(("exit", i))
        ts = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        [t.start() for t in ts]
        [t.join(timeout=10) for t in ts]
        self.assertEqual(len(order), 8)
        for k in range(0, 8, 2):   # enter/exit 必须成对相邻 = 互斥成立
            self.assertEqual(order[k][0], "enter")
            self.assertEqual(order[k + 1][0], "exit")
            self.assertEqual(order[k][1], order[k + 1][1])


class TestPidAlive(unittest.TestCase):
    def test_self_alive(self):
        self.assertTrue(cli._pid_alive(os.getpid()))

    def test_dead_pid(self):
        import subprocess
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait(timeout=30)
        self.assertFalse(cli._pid_alive(p.pid))

    def test_invalid_pid(self):
        self.assertFalse(cli._pid_alive(0))
        self.assertFalse(cli._pid_alive(-1))


class TestDaemonStopFile(unittest.TestCase):
    def test_stop_file_consumed(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(config, "DATA_DIR", Path(td)):
                self.assertFalse(daemon._stop_requested())
                (Path(td) / "daemon.stop").write_text("123")
                self.assertTrue(daemon._stop_requested())
                self.assertFalse((Path(td) / "daemon.stop").exists())
                self.assertFalse(daemon._stop_requested())


class TestCompositor(unittest.TestCase):
    def test_windows_branch(self):
        with mock.patch.object(compositor.sys, "platform", "win32"):
            self.assertEqual(compositor.detect(), "windows")
            self.assertIn("Windows", compositor.describe())


class TestAddressProbe(unittest.TestCase):
    def test_netipaddress_array(self):
        txt = ('[{"InterfaceAlias":"以太网","IPAddress":"192.168.1.23","PrefixLength":24},'
               '{"InterfaceAlias":"Loopback","IPAddress":"127.0.0.1","PrefixLength":8},'
               '{"InterfaceAlias":"APIPA","IPAddress":"169.254.1.2","PrefixLength":16}]')
        self.assertEqual(address._parse_netipaddress(txt), [("以太网", "192.168.1.23", 24)])

    def test_netipaddress_single_and_empty(self):
        txt = '{"InterfaceAlias":"Wi-Fi","IPAddress":"10.0.0.5","PrefixLength":16}'
        self.assertEqual(address._parse_netipaddress(txt), [("Wi-Fi", "10.0.0.5", 16)])
        self.assertEqual(address._parse_netipaddress(""), [])
        self.assertEqual(address._parse_netipaddress("not json"), [])

    def test_ipconfig_chinese(self):
        txt = ("以太网适配器 以太网:\n\n"
               "   连接特定的 DNS 后缀 . . . . . . :\n"
               "   IPv4 地址 . . . . . . . . . . . . : 192.168.1.23\n"
               "   子网掩码  . . . . . . . . . . . . : 255.255.255.0\n"
               "   默认网关. . . . . . . . . . . . . : 192.168.1.1\n")
        self.assertEqual(address._parse_ipconfig(txt), [("以太网适配器 以太网", "192.168.1.23", 24)])

    def test_ipconfig_english_multi(self):
        txt = ("Ethernet adapter Ethernet:\n"
               "   IPv4 Address. . . . . . . . . . . : 10.1.2.3\n"
               "   Subnet Mask . . . . . . . . . . . : 255.255.0.0\n"
               "   Default Gateway . . . . . . . . . : 10.1.0.1\n\n"
               "Ethernet adapter vEthernet (WSL):\n"
               "   IPv4 Address. . . . . . . . . . . : 169.254.5.6\n"
               "   Subnet Mask . . . . . . . . . . . : 255.255.0.0\n")
        self.assertEqual(address._parse_ipconfig(txt), [("Ethernet adapter Ethernet", "10.1.2.3", 16)])


class TestPowerShellInit(unittest.TestCase):
    def test_snippet_markers_and_prompt(self):
        self.assertIn(">>> console_pet >>>", cli.PS_SNIPPET)
        self.assertIn("<<< console_pet <<<", cli.PS_SNIPPET)
        self.assertIn("function global:prompt", cli.PS_SNIPPET)
        self.assertIn("pet notify", cli.PS_SNIPPET)
        self.assertIn("pet prompt", cli.PS_SNIPPET)

    def test_install_idempotent(self):
        import argparse
        with tempfile.TemporaryDirectory() as td:
            profile = str(Path(td) / "sub" / "profile.ps1")
            with mock.patch.object(cli, "_powershell_profile_path", return_value=profile):
                cli._init_powershell(argparse.Namespace(install=True))
                content = Path(profile).read_text(encoding="utf-8")
                self.assertIn(">>> console_pet >>>", content)
                cli._init_powershell(argparse.Namespace(install=True))   # 第二次不重复追加
                self.assertEqual(Path(profile).read_text(encoding="utf-8"), content)


@unittest.skipUnless(sys.platform == "win32", "Windows 专属")
class TestSingleInstance(unittest.TestCase):
    def test_mutex_guard(self):
        from console_pet.desktop import _single_instance_guard
        h1 = _single_instance_guard()
        if h1 is None:
            self.skipTest("桌面宠物正在运行（互斥体被占用），跳过本测试")
        self.assertTrue(h1)
        self.assertIsNone(_single_instance_guard())   # 同会话第二个实例被拒
        import ctypes
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h1))
        h2 = _single_instance_guard()   # 释放后可再次启动
        self.assertTrue(h2)
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h2))


if __name__ == "__main__":
    unittest.main()
