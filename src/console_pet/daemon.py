"""Background life daemon: feeds the pet from cc-switch usage and lives a life."""
from __future__ import annotations
import os, signal, sys, time
from . import config, life, state

_running = True

def _stop(sig, frame):
    global _running
    _running = False

def _stop_requested() -> bool:
    """Windows 优雅停止通道：cli daemon stop 写标记文件，这里检查并消费。"""
    p = config.DATA_DIR / "daemon.stop"
    if p.exists():
        try:
            p.unlink()
        except OSError:
            pass
        return True
    return False

def main():
    config.ensure_dirs()
    (config.DATA_DIR / "daemon.stop").unlink(missing_ok=True)   # 清残留标记，防新进程秒退
    config.PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _stop)   # Windows Ctrl+Break
    cfg = config.load_config()
    from . import net
    net.start_threads()
    try:
        while _running:
            try:
                life.check_setup_warnings()   # 全新安装未孵化也要提醒配置
            except Exception as e:
                sys.stderr.write(f"setup warn error: {e}\n")
            try:
                for pid in (config.list_pets() or ([config.active_pet()] if config.active_pet() else [])):
                    with state.locked(pid):              # 按pid独立tick，不改全局active
                        st = state.load(pid)
                        if st and st.get("genome"):
                            life.tick(st, cfg)
                            state.save(st, pid)
            except Exception as e:
                sys.stderr.write(f"tick error: {e}\n")
            for _ in range(int(cfg["tick_seconds"])):
                if not _running:
                    break
                if sys.platform == "win32" and _stop_requested():
                    _stop(None, None)
                    break
                time.sleep(1)
    finally:
        try:
            config.PID_FILE.unlink()
        except FileNotFoundError:
            pass

if __name__ == "__main__":
    main()
