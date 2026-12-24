"""Background life daemon: feeds the pet from cc-switch usage and lives a life."""
from __future__ import annotations
import os, signal, sys, time
from . import config, life, state

_running = True

def _stop(sig, frame):
    global _running
    _running = False

def main():
    config.ensure_dirs()
    config.PID_FILE.write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    cfg = config.load_config()
    from . import net
    net.start_threads()
    try:
        while _running:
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
                time.sleep(1)
    finally:
        try:
            config.PID_FILE.unlink()
        except FileNotFoundError:
            pass

if __name__ == "__main__":
    main()
