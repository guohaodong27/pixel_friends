"""打包入口多路复用：pf.exe <子命令> 与 pf-desktop.exe 共用。

冻结（PyInstaller）后 sys.executable 是 exe 而非 python，`-m`/`-c` 失效，
守护进程/3D 预览等子进程改走 exe 隐藏子命令：daemon-run / voxel / desktop。
pip 安装仍走 pyproject 的常规 entry points，不受影响。
"""
from __future__ import annotations
import sys


def _dispatch(argv):
    if argv and argv[0] == "daemon-run":
        from .daemon import main
        main()
        return True
    if argv and argv[0] == "voxel":
        from .desktop import voxel_main
        voxel_main()
        return True
    if argv and argv[0] == "desktop":
        from .desktop import main
        main()
        return True
    return False


def main():
    """pf.exe：无隐藏子命令时走 CLI。"""
    argv = sys.argv[1:]
    if not _dispatch(argv):
        from .cli import main as cli_main
        cli_main(argv or None)


def desktop_entry():
    """pf-desktop.exe：无参数直接进桌面；voxel/daemon-run 子命令供自调用。"""
    argv = sys.argv[1:]
    if not _dispatch(argv):
        from .desktop import main
        main()


if __name__ == "__main__":
    main()
