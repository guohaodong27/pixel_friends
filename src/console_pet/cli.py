"""pet / pet_chat command line interface."""
from __future__ import annotations
import argparse, json, os, random, signal, sys, time
from . import config, events, llm, life, state
from .genome import ACCESSORY_NAMES, MUTATIONS, FRIEND_POOL, get_mutations
from .sprites import render_pet
from .render import print_sprite

MAG = "\x1b[35m"; DIM = "\x1b[2m"; BOLD = "\x1b[1m"; RST = "\x1b[0m"

def _grid(st, frame=0, action="idle", view="front"):
    from .outfits import get_outfits
    prog = min(1.0, st["energy"] / max(0.1, config.load_config()["egg_hatch_energy"]))
    return render_pet(st["genome"], st["stage"], frame=frame,
                      accessory=st.get("accessory", "none"), egg_progress=prog, action=action,
                      outfit=get_outfits().get(st.get("outfit")), view=view)

def _require_pet():
    st = state.load()
    if not st or not st.get("genome"):
        print("还没有宠物哦，先用 `pet hatch -d \"一句描述\"` 孵化一只吧！")
        from .life import setup_issues
        for _, _txt in setup_issues():
            print(f"{DIM}⚙️ {_txt}{RST}")
        sys.exit(1)
    return st

def _banner(st):
    cfg = config.load_config()
    nxt = state.next_level_energy(st["level"], cfg)
    pct = min(100, int(100 * st["energy"] / nxt)) if nxt else 100
    bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
    print(f"{BOLD}{MAG}{st['name']}{RST} · {state.STAGE_NAMES[st['stage']]} · Lv{st['level']}")
    print(f"{DIM}能量 {st['energy']:.0f}/{nxt:.0f} {bar} {pct}%{RST}")

# ---------------- commands ----------------

def create_pet(desc, photo, name=None, now=False, design=None):
    """设计并建立一只宠物，存档+激活+出生通知，返回 state。"""
    from .chat import design_pet
    d = design or design_pet(desc, photo)
    st = state.default_state()
    st.update({"name": name or d["name"], "desc": desc or "一只可爱的像素小宠物",
               "genome": d["genome"], "hatch_date": time.strftime("%Y-%m-%d")})
    for k in ("species", "base_animal", "style", "lore"):   # 物种设定随领养存档
        if d.get(k):
            st[k] = d[k]
    if now:
        st["hatched"] = True
        st["level"] = max(1, st["level"])
        st["stage"] = "baby"
    import secrets
    pid = secrets.token_hex(4)
    st["pet_id"] = pid
    st["home_name"] = st["name"] + "窝"
    config.set_active(pid)
    config.pet_dir(pid).mkdir(parents=True, exist_ok=True)
    with state.locked():
        state.save(st)
    events.notify("born", f"🥚 「{st['name']}」来到了领养中心…写代码产生的 token 会喂养它长大！")
    def _pregen():
        try:
            from . import actions
            with state.locked():
                s2 = state.load()
                if s2 and not s2.get("learned_actions"):
                    actions.pregen(s2, 4)
                    state.save(s2)
        except Exception:
            pass
    import threading
    threading.Thread(target=_pregen, daemon=True).start()
    return st

def cmd_hatch(a):
    old = state.load()
    if old and old.get("genome") and not a.force:
        print(f"已经有「{old['name']}」啦！想重新孵化请加 --force，或去领养中心 pet adopt。")
        sys.exit(1)
    desc = a.desc or input("用一句话描述你想要的宠物（比如：奶油色垂耳兔，眼睛亮晶晶）：\n> ").strip()
    photo = a.photo
    if photo and not os.path.exists(photo):
        print(f"照片不存在：{photo}"); sys.exit(1)
    print(f"{DIM}正在孕育中…（LLM 设计外观与名字）{RST}", flush=True)
    st = create_pet(desc, photo, name=a.name, now=a.now)
    print()
    print_sprite(_grid(st))
    _banner(st)
    if st["hatched"]:
        print(f"\n{MAG}{st['name']}{RST}：初次见面！我是{st['desc']}，以后就住在你的终端里啦～")
    print(f"{DIM}提示：pet status · pet_chat 你好呀 · pet init --install 接入提示符{RST}")

def cmd_adopt(a):
    old = state.load()
    if old and old.get("genome") and not a.force:
        print(f"你已经有「{old['name']}」啦！想再领养一只请加 --force。")
        return
    from . import clerk
    from .chat import design_pet
    from .adoption import render_scene
    from .render import render_terminal
    grid, _ = render_scene()
    sys.stdout.write(render_terminal(grid, scale=1) + "\n")
    print(f"{MAG}🏠 领养中心 ADOPTION CENTER{RST}")
    print(f"{DIM}描述你想要的宠物，/photo <路径> 上传照片，/done 确认设计，/quit 离开{RST}\n")
    print(f"{MAG}店员{clerk.CLERK_NAME}{RST}：{clerk.greet()}")
    desc_parts, photo, hist = [], None, []
    while True:
        try:
            text = input(f"{BOLD}你>{RST} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(); return
        if not text:
            continue
        if text in ("/quit", "/exit", "/q"):
            print(f"{MAG}{clerk.CLERK_NAME}{RST}：好哒，下次再来玩～"); return
        if text.startswith("/photo"):
            parts = text.split(maxsplit=1)
            p = parts[1] if len(parts) > 1 else ""
            if p and os.path.exists(p):
                photo = p
                print(f"{MAG}{clerk.CLERK_NAME}{RST}：收到照片啦！我看看…这就按它的样子来设计～")
            else:
                print(f"{DIM}照片不存在：{p}{RST}")
            continue
        if text in ("/done", "/confirm", "确认", "领养", "就这个", "就它了"):
            break
        desc_parts.append(text); hist.append(("user", text))
        r = clerk.reply(hist, text, photo is not None)
        hist.append(("clerk", r))
        print(f"{MAG}{clerk.CLERK_NAME}{RST}：{r}")
    desc = " ".join(desc_parts) or (a.desc or "")
    while True:
        print(f"{DIM}正在孕育中…{RST}", flush=True)
        d = design_pet(desc, photo)
        preview = state.default_state()
        preview.update({"name": d["name"], "genome": d["genome"], "desc": desc,
                        "hatched": True, "stage": "baby", "level": 1})
        print()
        print_sprite(_grid(preview))
        print(f"{BOLD}{MAG}{d['name']}{RST} · {desc or '可爱的像素小宠物'}")
        try:
            ans = input("领养它吗？[回车/Y 领养 · 输入修改意见再改改 · n 取消] ").strip()
        except (EOFError, KeyboardInterrupt):
            print(); return
        if ans.lower() in ("n", "no", "取消"):
            print(f"{MAG}{clerk.CLERK_NAME}{RST}：没关系，缘分到了再来～"); return
        if ans.lower() in ("", "y", "yes", "好", "领养", "确认"):
            break
        desc = (desc + " " + ans).strip()
    st = create_pet(desc, photo, name=d["name"], now=True, design=d)
    print(f"\n{MAG}{clerk.CLERK_NAME}{RST}：领养手续办好啦！{st['name']}以后就跟你回家咯～")
    print(f"{MAG}{st['name']}{RST}：初次见面！以后请多关照呀 (๑´ω`๑)")
    print(f"{DIM}pet status · pet_chat 你好呀 · pet init --install 接入提示符 · pet-desktop 桌面宠物{RST}")

def cmd_show(a):
    st = _require_pet()
    if getattr(a, "closeup", None):
        from .sprites import render_closeup
        print_sprite(render_closeup(st["genome"], a.closeup), scale=a.scale)
        if not a.no_banner:
            _banner(st)
        return
    print_sprite(_grid(st, a.frame, getattr(a, "action", "idle"), getattr(a, "view", "front")), scale=a.scale)
    if not a.no_banner:
        _banner(st)

def cmd_status(a):
    st = _require_pet()
    print_sprite(_grid(st))
    _banner(st)
    print(f"设定：{st['desc']}")
    pm = st.get("pending_mutation")
    if pm:
        mins = max(0, int((pm["mature_at"] - time.time()) / 60))
        print(f"{MAG}预兆❗ {pm['omen']}{RST} {DIM}(似乎还差 ~{mins} 分钟){RST}")
    if st["mutations"]:
        print("变化：" + " ".join(get_mutations()[m]["icon"] + get_mutations()[m]["result"].rstrip("！") for m in st["mutations"]))
    print(f"装扮：{ACCESSORY_NAMES.get(st.get('accessory','none'),'无')}  衣橱：{'、'.join(ACCESSORY_NAMES[w] for w in st['wardrobe'])}")
    if st.get("friends"):
        print("朋友：" + "、".join(f"{f['name']}({f['species']})" for f in st["friends"]))
    if st.get("souvenirs"):
        print("纪念品：" + "、".join(s["item"] for s in st["souvenirs"][-6:]))
    from . import emotion
    emotion.init(st)
    print("性格：" + " ".join(f"{k}{'▰'*int(v*5)}{'▱'*(5-int(v*5))}" for k,v in st["personality"].items()))
    print("需求：" + " ".join(f"{k}{int(v)}" for k,v in st["needs"].items()))
    if st.get("pending_request"):
        print(f"{MAG}❓ 待回应需求：{st['pending_request']['text']}{RST}")
    print(f"{DIM}聊天 {st['chat_count']} 次 · 今日用量{'已' if st.get('last_usage_date')==time.strftime('%Y-%m-%d') else '未'}进食{RST}")
    from .life import setup_issues
    for _, _txt in setup_issues():
        print(f"{DIM}⚙️ {_txt}{RST}")

def cmd_prompt(a):
    st = state.load()
    if not st or not st.get("genome"):
        return
    if st["stage"] == "egg":
        seg = "🥚孵化中"
    else:
        seg = f"🐾{st['name']}·Lv{st['level']}"
    if st.get("pending_mutation"):
        seg += "❗"
    from . import net
    knock_n = len(net.knocks())
    if knock_n:
        seg += f"🔔{knock_n}"
    unread = len(events.read_all(config.notify_file())) - st.get("console_cursor", 0)
    if unread > 0:
        seg += f"💬{unread}"
    sys.stdout.write(seg + " ")

def cmd_notify(a):
    with state.locked():
        st = state.load()
        machine = False
        if not st:
            st = events.machine_cursor_st(); machine = True
        msgs = events.pending(st, "console")
        if not msgs:
            return
        for m in msgs[-3:]:
            print(f"{MAG}🐾 {st['name']}{RST}：{m['text']}")
        if len(msgs) > 3:
            print(f"{DIM}（还有 {len(msgs)-3} 条更早的留言，pet diary 查看）{RST}")
        if not a.peek:
            events.advance(st, "console")
            if machine:
                events.save_machine_cursors(st)
            else:
                state.save(st)

def _chat_once(st, text, want_quick=False):
    from .chat import reply
    with state.locked():
        st = state.load() or st
        r = reply(st, text, want_quick)
        state.save(st)
    print(f"{MAG}{st['name']}{RST}：{r['text']}")
    return r

def cmd_chat(a):
    st = _require_pet()
    if a.continuous:
        print(f"{DIM}和 {st['name']} 连续聊天中（/exit 退出）{RST}")
        if a.message:
            _chat_once(st, " ".join(a.message))
        while True:
            try:
                text = input(f"{BOLD}你>{RST} ").strip()
            except (EOFError, KeyboardInterrupt):
                print(); break
            if not text:
                continue
            if text in ("/exit", "/quit", "/q", "exit", "quit"):
                break
            _chat_once(st, text)
        print(f"{MAG}{st['name']}{RST}：拜拜～想我了就再来找我！")
    elif a.message:
        _chat_once(st, " ".join(a.message))
    else:
        print("用法：pet_chat <内容> 或 pet_chat -c 连续聊天")

def cmd_wear(a):
    with state.locked():
        st = _require_pet()
        if not a.item or a.item == "list":
            print("衣橱：" + "、".join(
                f"{ACCESSORY_NAMES[w]}({w})" + ("←穿着中" if w == st["accessory"] else "") for w in st["wardrobe"]))
            return
        key = a.item
        if key not in ACCESSORY_NAMES:
            key = next((k for k, v in ACCESSORY_NAMES.items() if v == a.item), None)
        if key not in st["wardrobe"]:
            print(f"还没有这件装扮哦。衣橱：{'、'.join(ACCESSORY_NAMES[w] for w in st['wardrobe'])}")
            return
        st["accessory"] = key
        state.save(st)
    print_sprite(_grid(st))
    print(f"{MAG}{st['name']}{RST}：嘿嘿，{ACCESSORY_NAMES[key]}好看吗？")

def cmd_event(kind):
    def run(a):
        with state.locked():
            st = _require_pet()
            got = life.random_event(st, force=kind)
            state.save(st)
        if not got:
            print("还在蛋里呢，孵出来才能出门玩～")
            return
        msgs = events.read_all(config.notify_file())
        if msgs:
            print(f"{MAG}{st['name']}{RST}：{msgs[-1]['text']}")
    return run

def cmd_friends(a):
    st = _require_pet()
    from . import friends as fr
    if not st.get("friends"):
        print("还没认识朋友，等它出门串门就会认识啦（或 pet visit 触发一次）。")
        return
    with state.locked():
        st = state.load()
        for f in st["friends"]:
            if not f.get("bio"):
                fr.enrich(st, f)
        state.save(st)
    name = getattr(a, "name", None)
    for f in st["friends"]:
        kind = f.get("kind") or ("网友" if f.get("npc") else "真实宠物")
        close = "·同城" if f.get("close") else ""
        ad = f.get("addr") or f.get("home") or ""
        print(f"{BOLD}{MAG}🐾 {f['name']}{RST} [{kind}{close}] — {f['species']}")
        if ad:
            print(f"    {DIM}{ad}{RST}")
        print("    " + fr.summary(f).replace("\n", "\n    "))
        if name and f["name"] == name:
            print(f"    {DIM}互动历史：{RST}")
            for h in f.get("history", [])[-8:]:
                print(f"      · [{h['kind']}] {h['note']}")
            print(f"    {DIM}它的经历：{RST}")
            for e in f.get("experiences", [])[-6:]:
                print(f"      · {e['note']}")
        print()

def cmd_diary(a):
    st = _require_pet()
    for e in events.read_all(config.events_file())[-15:]:
        t = time.strftime("%m-%d %H:%M", time.localtime(e["ts"]))
        print(f"{DIM}{t}{RST} {e['text']}")

def cmd_rename(a):
    with state.locked():
        st = _require_pet()
        old = st["name"]; st["name"] = a.name
        state.save(st)
    events.log_event("rename", f"「{old}」改名为「{a.name}」")
    print(f"好，以后就叫「{a.name}」啦！")

def _pid_alive(pid: int) -> bool:
    """跨平台进程存活探测。Windows 的 os.kill 对非 CTRL 信号会真杀进程，
    改用 OpenProcess+GetExitCodeProcess；POSIX 用 kill(pid, 0)。"""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code)) and code.value == 259)
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True   # 进程存在但不属于当前用户

def _daemon_argv() -> list:
    """守护进程启动命令：冻结后 exe 子命令，源码态 python -m。"""
    if getattr(sys, "frozen", False):
        return [sys.executable, "daemon-run"]
    return [sys.executable, "-m", "console_pet.daemon"]

def _daemon_alive() -> int | None:
    if not config.PID_FILE.exists():
        return None
    try:
        pid = int(config.PID_FILE.read_text(encoding="utf-8").strip())
    except ValueError:
        return None
    return pid if _pid_alive(pid) else None

def cmd_daemon(a):
    if a.action == "start":
        if _daemon_alive():
            print("守护进程已经在跑啦。"); return
        config.ensure_dirs()
        log = open(config.DATA_DIR / "daemon.log", "a", encoding="utf-8")
        import subprocess
        if sys.platform == "win32":
            DETACHED_PROCESS, CREATE_NEW_PROCESS_GROUP = 0x00000008, 0x00000200
            p = subprocess.Popen(_daemon_argv(),
                                 stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                 creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)
        else:
            p = subprocess.Popen(_daemon_argv(),
                                 stdout=log, stderr=log, start_new_session=True)
        print(f"宠物守护进程已启动 (pid {p.pid})，它会悄悄喂养/照顾你的宠物。")
    elif a.action == "stop":
        pid = _daemon_alive()
        if pid:
            if sys.platform == "win32":
                # 优雅退出：写停止标记文件，daemon 主循环每秒检查；3秒未退再强杀兜底
                stop_file = config.DATA_DIR / "daemon.stop"
                stop_file.write_text(str(pid), encoding="utf-8")
                for _ in range(30):
                    if not _pid_alive(pid):
                        break
                    time.sleep(0.1)
                if _pid_alive(pid):
                    os.kill(pid, signal.SIGTERM)   # Windows = TerminateProcess（兜底）
                    stop_file.unlink(missing_ok=True)
            else:
                os.kill(pid, signal.SIGTERM)
            print("已停止。")
        else:
            print("守护进程没有在运行。")
    elif a.action == "status":
        pid = _daemon_alive()
        print(f"运行中 (pid {pid})" if pid else "未运行。用 pet daemon start 启动。")
    else:
        from .daemon import main as dm
        dm()

def cmd_desktop(a):
    import os, subprocess, shutil
    # Wayland 下优先用系统 PySide6 + 原生 layer-shell（真置顶，凌驾全屏）
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" and os.environ.get("QT_WAYLAND_SHELL_INTEGRATION") != "layer-shell":
        sys_py = shutil.which("python3")
        has_sys_pyside = False
        if sys_py:
            try:
                r = subprocess.run([sys_py, "-c", "import PySide6"], capture_output=True, timeout=10)
                has_sys_pyside = (r.returncode == 0)
            except Exception:
                pass
        launcher = os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "pet-desktop-wayland")
        launcher = os.path.abspath(launcher)
        if has_sys_pyside and os.path.exists(launcher):
            os.execv("/bin/sh", ["/bin/sh", launcher])
    from .desktop import main as dm
    dm()

PS_SNIPPET = r'''# >>> console_pet >>>
# 像素朋友 (Pixel Friends) PowerShell 集成：提示符宠物段 + 未读留言
if (-not ("ConsolePet.VT" -as [type])) {
    try {
        Add-Type -Name VT -Namespace ConsolePet -MemberDefinition @"
[DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int n);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr h, out uint m);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr h, uint m);
"@
        $h = [ConsolePet.VT]::GetStdHandle(-11); $m = [uint32]0
        if ([ConsolePet.VT]::GetConsoleMode($h, [ref]$m)) {
            [ConsolePet.VT]::SetConsoleMode($h, $m -bor 4) | Out-Null   # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        }
    } catch {}
}
if (-not (Test-Path Function:\global:console_pet_orig_prompt)) {
    if (Test-Path Function:\global:prompt) {
        Copy-Item Function:\global:prompt Function:\global:console_pet_orig_prompt
    } else {
        function global:console_pet_orig_prompt {
            "PS $($executionContext.SessionState.Path.CurrentLocation)$('>' * ($nestedPromptLevel + 1)) "
        }
    }
}
function global:prompt {
    if (Get-Command pet -ErrorAction SilentlyContinue) {
        pet notify 2>$null
        $seg = (pet prompt 2>$null | Out-String).TrimEnd()
        if ($seg) { return "$seg $(console_pet_orig_prompt)" }
    }
    console_pet_orig_prompt
}
if (Get-Command pet -ErrorAction SilentlyContinue) { pet welcome --first 2>$null }
# <<< console_pet <<<'''

ZSH_SNIPPET = '''# >>> console_pet >>>
setopt PROMPT_SUBST
PROMPT='$(pet prompt 2>/dev/null) '"$PROMPT"
console_pet_precmd() { pet notify 2>/dev/null }
precmd_functions+=(console_pet_precmd)
# 终端启动：fastfetch 用桌宠当 logo（替代 pokemon-colorscripts）+ 一行紧凑问候
command -v pet >/dev/null && pet show --no-banner 2>/dev/null | fastfetch -c $HOME/.config/fastfetch/config-pet.jsonc --logo-type file-raw --logo-height 16 --logo-width 32 --logo -
command -v pet >/dev/null && pet welcome 2>/dev/null
# <<< console_pet <<<'''

def _powershell_profile_path():
    """$PROFILE.CurrentUserAllHosts：对 Windows PowerShell 5.1 与 PowerShell 7 都生效的宿主无关配置。"""
    import subprocess
    for exe in ("powershell", "pwsh"):
        try:
            r = subprocess.run([exe, "-NoProfile", "-Command", "$PROFILE.CurrentUserAllHosts"],
                               capture_output=True, text=True, encoding="oem",
                               errors="replace", timeout=15)
            p = r.stdout.strip()
            if p:
                return p
        except Exception:
            continue
    return str(config.Path.home() / "Documents" / "WindowsPowerShell" / "profile.ps1")

def _init_powershell(a):
    profile = config.Path(_powershell_profile_path())
    if not a.install:
        print(PS_SNIPPET)
        print(f"\n{DIM}把以上内容加到 {profile} 末尾（或运行 pet init --install 自动追加）{RST}")
        return
    content = profile.read_text(encoding="utf-8") if profile.exists() else ""
    if ">>> console_pet >>>" in content:
        print(f"{profile} 已经接入过了。")
        return
    profile.parent.mkdir(parents=True, exist_ok=True)
    with open(profile, "a", encoding="utf-8") as f:
        f.write("\n" + PS_SNIPPET + "\n")
    print(f"已追加到 {profile}，新开 PowerShell 即可看到宠物提示符。")

def cmd_init(a):
    if sys.platform == "win32":
        _init_powershell(a)
        return
    if not a.install:
        print(ZSH_SNIPPET)
        print(f"\n{DIM}把以上内容加到 ~/.zshrc 末尾（或运行 pet init --install 自动追加）{RST}")
        return
    zshrc = config.Path.home() / ".zshrc"
    content = zshrc.read_text(encoding="utf-8") if zshrc.exists() else ""
    if ">>> console_pet >>>" in content:
        print("~/.zshrc 已经接入过了。")
        return
    with open(zshrc, "a", encoding="utf-8") as f:
        f.write("\n" + ZSH_SNIPPET + "\n")
    from . import kwin
    if kwin.install_rule():
        print("已安装 KWin 置顶规则（Wayland 下宠物浮于所有窗口之上）。")
    print("已追加到 ~/.zshrc，新开终端即可看到宠物提示符。")

def cmd_tick(a):
    with state.locked():
        st = _require_pet()
        life.tick(st, config.load_config())
        state.save(st)
    print(f"tick 完成：能量 {st['energy']} Lv{st['level']} {state.STAGE_NAMES[st['stage']]}")


def cmd_greetings(a):
    from . import greetings as g
    st = state.load()
    me = st["name"] if st else "小宠物"
    rest = a.rest
    act = rest[0] if rest else "list"
    if act == "list":
        for i, t in enumerate(g.load()):
            print(f"  [{i}] {g.render(t, me)}")
        print(f'{DIM}pet greetings add "..." / rm N / edit N "..." / reset / pick{RST}')
    elif act == "add" and len(rest) >= 2:
        i = g.add(rest[1]); print(f"已添加 [{i}]：{g.render(rest[1], me)}")
    elif act == "rm" and len(rest) >= 2:
        print("已删除" if g.remove(int(rest[1])) else "序号不存在")
    elif act == "edit" and len(rest) >= 3:
        print("已修改" if g.edit(int(rest[1]), rest[2]) else "序号不存在")
    elif act == "reset":
        g.reset(); print("已恢复预置打招呼语")
    elif act == "pick":
        print(g.render(g.pick(), me))
    else:
        print('用法: pet greetings [list|add "..."|rm N|edit N "..."|reset|pick]')


def _llm_test():
    print("测试连通性…", flush=True)
    r = llm.ask("只回复两个字：喵呜", timeout=30)
    if r:
        print(f"✓ LLM 回复: {r}")
    else:
        print("✗ 未连通（将降级为内置口癖）。检查 url/key/model，或 pet llm models 查看可用模型。")

def cmd_setup(a):
    cfg = config.load_config()
    llm_cfg = dict(cfg.get("llm") or {})
    if a.protocol or a.base_url or a.api_key or a.model:
        if a.protocol: llm_cfg["protocol"] = a.protocol
        if a.base_url: llm_cfg["base_url"] = a.base_url
        if a.api_key: llm_cfg["api_key"] = a.api_key
        if a.model: llm_cfg["model"] = a.model
    else:
        print("选择 LLM 协议:")
        print("  [1] responses  (OpenAI Responses API, /responses)")
        print("  [2] openai     (chat/completions)")
        print("  [3] anthropic  (/messages)")
        print("  [4] claude-cli (本地 claude)")
        print("  [5] none       (离线口癖)")
        ch = input("> ").strip() or "1"
        proto = {"1":"responses","2":"openai","3":"anthropic","4":"claude-cli","5":"none"}.get(ch, "responses")
        llm_cfg["protocol"] = proto
        if proto in ("responses","openai","anthropic"):
            llm_cfg["base_url"] = input("Base URL (…/v1): ").strip() or llm_cfg.get("base_url","")
            import getpass
            k = getpass.getpass("API Key (不回显; 可填 env:VAR): ").strip()
            if k: llm_cfg["api_key"] = k
            llm_cfg["model"] = input("模型名: ").strip() or llm_cfg.get("model","")
    cfg["llm"] = llm_cfg
    config.save_config(cfg)
    print(f"已保存 (protocol={llm_cfg['protocol']}, model={llm_cfg.get('model') or '-'})，config 权限 600")
    if not a.no_test and llm_cfg["protocol"] != "none":
        _llm_test()

def cmd_llm(a):
    c = llm._llm_cfg()
    if a.action == "show":
        key = c.get("api_key","")
        masked = (key[:4]+"…"+key[-4:]) if len(key)>8 else ("env:…" if key.startswith("env:") else "(未设置)")
        print(f"protocol: {c.get('protocol')}\nbase_url: {c.get('base_url') or '-'}\n"
              f"model: {c.get('model') or '-'}\napi_key: {masked}\nvision: {c.get('vision')}")
    elif a.action == "test":
        _llm_test()
    elif a.action == "models":
        ms = llm.list_models()
        if not ms:
            print("无法获取模型列表（检查 url/key）"); return
        for m in ms:
            print(f"  {m['id']:38} {','.join(m.get('supported_protocols',[])):20} "
                  f"img={'image' in m.get('input_modalities',[])}")


def _community_key() -> str:
    return (config.load_config().get("community") or {}).get("key", "")

def _primary_iface(want=None):
    from . import address as addr
    ifaces = addr.probe()
    if want:
        return next(((i, ip, p) for i, ip, p in ifaces if i == want), None)
    for i, ip, p in ifaces:
        if not i.startswith(("docker", "br-", "veth", "Mihomo", "lo")):
            return (i, ip, p)
    return ifaces[0] if ifaces else None

def cmd_address(a):
    from . import address as addr
    st = _require_pet()
    key = _community_key()
    if not key:
        print("还没有社区密钥，先运行 pet community new"); return
    sel = _primary_iface(a.iface)
    if not sel:
        print("未探测到网络接口"); return
    ifn, ip, p = sel
    home = st.get("home_name") or st["name"] + "窝"
    print(f"网卡 {ifn}  {ip}/{p}  子网 {addr.canonical_subnet(ip, p)[0]}/{p}")
    print(f"家地址: {addr.encode_full(ip, p, key, home)}")

def cmd_community(a):
    from . import address as addr
    cfg = config.load_config()
    if a.action == "new":
        cfg.setdefault("community", {})["key"] = addr.new_community()
        config.save_config(cfg)
        print("已创建社区密钥（口令）：")
        print("  " + cfg["community"]["key"])
        print(f"{DIM}分享 pet invite 生成的邀请口令给朋友即可配对{RST}")
    else:
        k = _community_key()
        print(k or "(未创建，pet community new)")

def cmd_invite(a):
    from . import address as addr
    st = _require_pet()
    key = _community_key()
    if not key:
        print("先 pet community new"); return
    sel = _primary_iface(a.iface)
    if not sel:
        print("未探测到网络"); return
    ifn, ip, p = sel
    home = st.get("home_name") or st["name"] + "窝"
    print("邀请口令（地址即口令，含社区密钥，按密码对待）：")
    print("  " + addr.invitation(ip, p, key, home))

def cmd_resolve(a):
    from . import address as addr
    key = _community_key()
    if not key:
        print("需要社区密钥才能反解（pet community new / 配对）"); return
    try:
        if addr.is_virtual_addr(a.address):
            v, pet = addr.decode_virtual(a.address, key)
            print(f"网友虚拟地址：界域{v[0]}(≥256) 城市{v[1]} 区{v[2]} 门牌{v[3]}  宠物: {pet}")
            print(f"{DIM}虚拟界域，永不解析到真实IP；城市段相同=同城网友{RST}")
        else:
            ip, p, pet = addr.decode_full(a.address, key)
            print(f"IP: {ip}/{p}" + (f"  宠物: {pet}" if pet else ""))
    except Exception as e:
        print(f"无法反解（密钥不符或地址无效）: {e}")

def cmd_peephole(a):
    from . import address as addr
    from . import greetings as g
    from . import net
    if not a.invitation:
        ks = net.knocks()
        if not ks:
            print("猫眼外静悄悄的，没有人敲门～"); return
        for i, k in enumerate(ks):
            t = time.strftime("%m-%d %H:%M", time.localtime(k["ts"]))
            print(f"  [{i}] {t}  {k['from']}：{k['greeting']}  指纹{k['fp']}")
        print(f"{DIM}pet door open N 开门 / pet door close N 不开{RST}")
        return
    key = _community_key()
    inv = a.invitation
    if key and "||" not in inv:
        inv = key + "||" + inv
    knocker = a.knocker or "神秘来客"
    greet = g.render(g.pick(), knocker)
    try:
        card = addr.peephole_card(inv, knocker, greet)
        print("猫眼 🔍 验证信息：")
        for k, v in card.items():
            print(f"  {k}: {v}")
    except Exception as e:
        print(f"无法验证: {e}")

def cmd_list(a):
    act = config.active_pet()
    for pid in config.list_pets():
        f = config.PETS_DIR / pid / "state.json"
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        mark = "←当前" if pid == act else ""
        hn = st.get('home_name') or (st.get('name','') + '窝')
        print(f"  {pid}  {st.get('name','?')} · Lv{st.get('level',0)} · {hn} {mark}")

def cmd_switch(a):
    target = a.target
    act = config.active_pet()
    for pid in config.list_pets():
        f = config.PETS_DIR / pid / "state.json"
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if target in (pid, st.get("name"), st.get("home_name")):
            config.set_active(pid)
            print(f"已切换到「{st.get('name')}」({pid})")
            return
    print(f"找不到宠物：{target}（pet list 查看）")


def cmd_explore(a):
    st = _require_pet()
    from . import life
    with state.locked():
        st = state.load()
        print(f"{DIM}🎒 {st['name']}有了自己的小想法，拿着零花钱出发探险…{RST}", flush=True)
        r = life.explore(st)
        state.save(st)
    for b in r["bubbles"]:
        print(f"{MAG}{st['name']}{RST}：{b}")
    print(f"{DIM}（零花钱剩余 {__import__('console_pet.budget', fromlist=['usage']).usage()['remaining']}）{RST}")

def cmd_wish(a):
    st = _require_pet()
    from . import emotion
    emotion.init(st)
    req = st.get("pending_request")
    if not req:
        print("现在没有待回应的小需求～（宠物会偶尔提出奇怪的小请求）")
        return
    mins = max(0, int((req["deadline"] - time.time()) / 60))
    print(f"{MAG}❓ {st['name']}的小需求{RST}（{req['kind']}）：{req['text']}")
    print(f"{DIM}pet yes 答应 / pet no 拒绝（~{mins}分钟后自动婉拒）{RST}")

def _answer(accept):
    def run(a):
        from . import emotion
        with state.locked():
            st = _require_pet()
            line = emotion.respond(st, accept)
            state.save(st)
        print(f"{MAG}{st['name']}{RST}：{line}")
        print_sprite(_grid(st, 0, "sparkle" if accept else "turn"))
    return run


def cmd_nearby(a):
    from . import net
    if not net.enabled():
        print("内网发现未开启（config.json network.enable=true，opt-in）"); return
    nb = net.nearby()
    if not nb:
        print("附近还没发现其他宠物（确保同社区且对方开启了发现）"); return
    for v in nb:
        print(f"  🐾 {v['name']}  {v.get('species','')}  @{v.get('ip')}  {v.get('home','')}")

def cmd_knock(a):
    from . import net, greetings as g
    st = _require_pet()
    greeting = a.greeting or g.render(g.pick(), st["name"])
    try:
        ip, pet = net.send_knock(a.invitation, greeting)
        print(f"已向 {pet}（{ip}）敲门：{greeting}")
    except Exception as e:
        print(f"敲门失败: {e}")

def cmd_door(a):
    from . import net
    ks = net.knocks()
    if not (0 <= a.index < len(ks)):
        print("序号不存在（pet peephole 查看）"); return
    k = ks[a.index]
    if a.action == "open":
        from . import emotion
        elapsed = time.time() - k.get("ts", time.time())
        quick = elapsed < 120                      # 2分钟内验证通过算"快"
        with state.locked():
            st = state.load()
            st.setdefault("friends", []).append(
                {"name": k["from"], "species": "远方的朋友", "npc": False, "kind": "真实宠物",
                 "home": k.get("home"), "ip": k.get("ip")})
            emotion.cheer(st, 0.4 if quick else 0.2, 2 if quick else 1, cause="开门交到新朋友")
            state.save(st)
        net.send_accept(k.get("ip"), st["name"], quick)   # 让敲门方也开心
        tag = "飞快" if quick else ""
        events.notify("door", f"🚪 你{tag}开门认识了 {k['from']}！两个小家伙{'开心坏了' if quick else '都好开心'}～")
        print(f"已开门，{k['from']} 成了朋友！{'响应超快，双方都开心坏了！' if quick else '双方都好开心～'}")
    else:
        print(f"婉拒了 {k['from']} 的敲门。")
    net.clear_knock(a.index)

def cmd_visit(a):
    from . import net
    st = _require_pet()
    msg = a.message or "我来串门啦～"
    try:
        print(net.visit(a.address, msg))
    except Exception as e:
        print(f"串门失败（对方离线或不在同社区）: {e}")

def cmd_activity(a):
    from .chat import ACTIVITY_NAME
    with state.locked():
        st = _require_pet()
        if a.name in ("off", "回来", "无"):
            st["activity"] = None
            state.save(st)
            print(f"{st['name']} 回来陪你啦～")
        elif a.name in ACTIVITY_NAME:
            st["activity"] = a.name
            state.save(st)
            print(f"{st['name']} 去{ACTIVITY_NAME[a.name]}了（保持静态，pet activity off 叫回）")
        else:
            print("可选: rest 休息 / tv 看电视 / game 玩游戏 / room 回房间 / off 回来")
            print("当前: " + (ACTIVITY_NAME.get(st.get("activity"), "无")))

def cmd_mutations(a):
    from . import genome
    if a.action == "generate":
        print(f"{DIM}LLM 正在构思新的预兆规则…{RST}", flush=True)
        new = genome.generate_mutations(a.count)
        if not new:
            print("没有可生成的新特征了（或 LLM 未连通）。")
            return
        for m in new:
            print(f"  {m['icon']} {m['key']}: {m['omen']} → {m['result']}")
        print(f"{DIM}已加入规则库，宠物发育时可能触发{RST}")
    else:
        ms = genome.get_mutations()
        st = state.load() or {}
        have = set(st.get("mutations", []))
        for k, m in ms.items():
            mark = " ✓已长出" if k in have else ""
            print(f"  {m.get('icon','')} {m['omen']} → {m['result']}{mark}")
        print(f"{DIM}共 {len(ms)} 条 · pet mutations generate N 用 LLM 扩充{RST}")

def cmd_outfits(a):
    from . import outfits
    if a.action == "generate":
        fest = a.festival or outfits.festival_today() or "christmas"
        print(f"{DIM}LLM 为「{outfits.FESTIVALS.get(fest,{}).get('name',fest)}」设计装扮…{RST}", flush=True)
        new = outfits.generate_outfits(fest, a.count)
        if not new:
            print("没有生成新装扮（LLM 未连通或无可用原语）。"); return
        for o in new:
            print(f"  🎀 {o['name']}({o['id']}): {o['prompt']}")
    else:
        st = state.load() or {}
        cur = st.get("outfit")
        for oid, o in outfits.get_outfits().items():
            mark = " ←穿着" if oid == cur else ""
            print(f"  {o['name']}({oid}) [{o.get('festival','')}] {o['prompt']}{mark}")
        print(f"{DIM}pet outfit <id> 穿上 / pet outfit off 脱下 / pet outfit auto 按节日{RST}")

def cmd_outfit(a):
    from . import outfits
    with state.locked():
        st = _require_pet()
        if a.name in ("off", "脱下"):
            st["outfit"] = None; state.save(st)
            print("装扮脱下啦～"); return
        if a.name == "auto":
            fest = outfits.festival_today()
            if not fest:
                print("今天不是特殊节日哦～"); return
            cand = [oid for oid, o in outfits.get_outfits().items() if o.get("festival") == fest]
            if not cand:
                print(f"今天是{outfits.FESTIVALS[fest]['name']}，但还没有对应装扮，pet outfits generate 生成"); return
            st["outfit"] = cand[0]; state.save(st)
            when = (f"明天就是{outfits.FESTIVALS[fest]['name']}啦" if outfits.is_festival_eve(fest)
                    else f"今天是{outfits.FESTIVALS[fest]['name']}")
            print(f"{when}！穿上了「{outfits.get_outfits()[cand[0]]['name']}」🎀")
            return
        oid = a.name
        og = outfits.get_outfits()
        if oid not in og:
            oid = next((k for k, o in og.items() if o["name"] == a.name), None)
        if not oid:
            print(f"没有这件装扮：{a.name}（pet outfits 查看）"); return
        st["outfit"] = oid; state.save(st)
    print_sprite(_grid(st))
    print(f"{MAG}{st['name']}{RST}：嘿嘿，{outfits.get_outfits()[oid]['name']}好看吗？")

def cmd_festival(a):
    from . import outfits, life
    fest = a.name or outfits.festival_today()
    if not fest or fest not in outfits.FESTIVALS:
        print("今天不是节日或未知节日。可选: " + ", ".join(outfits.FESTIVALS)); return
    f = outfits.FESTIVALS[fest]
    with state.locked():
        st = _require_pet()
        st["festival_action"] = f["action"]
        st["festival_action_until"] = state.now() + 1800
        state.save(st)
    when = f"明天就是{f['name']}" if outfits.is_festival_eve(fest) else f"今天是{f['name']}"
    text, quick = life._pet_line(
        f"{when}，你正做着节日限定动作（{f['action']}）预热庆祝，热情邀请用户{f['invite']}。",
        [f"{when}！{f['invite']}～"], want_quick=True)
    events.notify("festival_invite", f"🎉 {text}", quick or ["好呀一起！", "谢谢～"])
    print(f"{MAG}{st['name']}{RST}：{text}")
    print_sprite(_grid(st, 0, f["action"]))

def cmd_memories(a):
    from . import memories
    if a.action == "add":
        m = memories.add_memory(a.name, a.month, a.day, a.type or "custom")
        print(f"已记住：{m['name']}（{m['month']}月{m['day']}日）")
    elif a.action == "rm":
        print("已忘记" if memories.remove_memory(a.name) else "没找到这条记忆")
    else:
        ms = memories.get_memories()
        if not ms:
            print("还没有记住的个人纪念日（聊天中提到生日/纪念日我会记住，或 pet memories add）")
        for m in ms:
            print(f"  {m['id']}  {m['name']}  {m['month']}月{m['day']}日  [{m['type']}]")
        print(f"{DIM}pet memories add <名字> <月> <日> [类型] / rm <id>{RST}")

def cmd_memorial(a):
    from . import memories
    cur = memories.memorial_today()
    if cur:
        m = memories.NATIONAL_MEMORIALS[cur]
        print(f"🕯️ 今天：{m['name']}（{m['kind']}）")
        print(f"  主题：{m['theme']}  着装：{m['attire']}  庄严肃穆")
    print("国家纪念日：")
    for mid, m in memories.NATIONAL_MEMORIALS.items():
        ds = "、".join(f"{mo}/{d}" for mo, d in m["dates"])
        print(f"  {ds}  {m['name']}  [{m['attire']}]")

def cmd_memory(a):
    from . import memory
    with state.locked():
        st = _require_pet()
        if a.action == "record":
            m = memory.record(st, a.text, "event", a.importance or 0.5)
            state.save(st)
            print(f"已记下：{m['text']}（强度{m['strength']}）")
        elif a.action == "recall":
            ms = memory.recall(st, a.text or "")
            state.save(st)
            for m in ms:
                print(f"  [{memory.tier(m['strength'])} {m['strength']}] {m['text']} (想起{m['recalls']}次)")
        elif a.action == "forget":
            st["episodic"] = [m for m in st.get("episodic", []) if m["id"] != a.text]
            state.save(st); print("已忘记")
        else:
            ms = sorted(st.get("episodic", []), key=lambda x: x["strength"], reverse=True)
            if not ms:
                print("还没有情景记忆（经历的事会记下，随时间模糊遗忘）")
            for m in ms:
                print(f"  {m['id']} [{memory.tier(m['strength'])} {m['strength']}] {m['text']}")
            print(f"{DIM}pet memory record <text> [重要性] / recall <关键词> / forget <id>{RST}")

def cmd_actions(a):
    from . import actions, packages
    st = _require_pet()
    if a.action == "packages":
        for pk in packages.list_packages():
            mark = "✓已安装" if pk["installed"] else "可安装"
            print(f"  {pk['id']:10} {pk['name']} ({pk['count']}个动作) [{pk['source']}] {mark} — {pk['desc']}")
        print(f"{DIM}pet actions install <包id> 下载安装训练计划{RST}")
        return
    if a.action == "install":
        data = packages.install_package(a.name)
        if data:
            print(f"已安装训练计划「{data.get('name', a.name)}」，新增 {len(data.get('actions', []))} 个动作！")
        else:
            print(f"安装失败：{a.name}（pet actions packages 查看可用包）")
        return
    if a.action == "show":
        act = actions.get_action(st, a.name)
        if not act:
            print(f"不会这个动作：{a.name}（pet actions learned 查看自创动作）"); return
        print(f"{MAG}店员小领{RST}：哇，这是「{act['name']}」！{act.get('desc','')}")
        print(f"{MAG}店员小领{RST}：我把这个教给这里的小动物好吗？（会向官方动作仓库发起 PR/MR）")
        try:
            ans = input("同意贡献吗？[y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print(); return
        if ans != "y":
            print("店员小领：好哒，那先留着你自己玩～"); return
        res = actions.contribute(act, st)
        if res.get("pr"):
            print(f"✓ 已发起 PR/MR：{res['pr']}")
        elif res.get("mode") == "git":
            print(f"✓ 已提交到分支 {res.get('branch')}（未配置 gh/glab，请手动推送发起 PR）")
        else:
            print(f"✓ 贡献文件已导出：{res['file']}")
            print(f"{DIM}配置 action_repo.mode=git + path 可自动建分支提交并发起 PR/MR{RST}")
        return
    if a.action == "pregen":
        n = actions.pregen(st, 4)
        with state.locked():
            s2 = state.load(); s2["learned_actions"] = st.get("learned_actions", []); state.save(s2)
        print(f"已预先编创 {n} 个本地动作备用（pet actions learned 查看）")
        return
    if a.action == "contribute":
        act = actions.get_action(st, a.name)
        if not act:
            print(f"不会这个动作：{a.name}"); return
        res = actions.contribute(act, st)
        print(f"贡献：{res.get('pr') or res.get('branch') or res['file']}")
        return
    with state.locked():
        st = state.load()
        if a.action == "learn":
            act = actions.generate_action(st)
            if not act:
                state.save(st); print("LLM 没编出来（未连通？）"); return
            st["showing_off"] = act["id"]; st["showing_off_until"] = state.now() + 180
            st["last_learn_at"] = state.now()
            state.save(st)
            print(f"{MAG}{st['name']}{RST}：✨ 我学会新动作「{act['name']}」啦！{act['desc']} 快看快看～")
            print_sprite(_grid(st, 1, act))
        elif a.action == "perform":
            act = actions.get_action(st, a.name)
            if not act:
                state.save(st); print(f"不会这个动作：{a.name}"); return
            st["showing_off"] = act["id"]; st["showing_off_until"] = state.now() + 120
            state.save(st)
            print(f"{MAG}{st['name']}{RST}：看好咯——{act['name']}！")
            print_sprite(_grid(st, 1, act))
        elif a.action == "learned":
            la = st.get("learned_actions", [])
            if not la:
                print("还没学会自创动作（pet actions learn）")
            for act in la:
                print(f"  {act['id']}  {act['name']}  — {act['desc']}  [本地]")
            print(f"{DIM}pet actions show <名字> 给店员看，可贡献到官方仓库{RST}")
        else:
            rep = actions.repertoire(st)
            print(f"动作库共 {len(rep)} 个（内置+训练计划+本地自创）")
            la = st.get("learned_actions", [])
            print(f"本地自创 {len(la)} 个 · 已安装训练计划 {len(packages.installed_names())} 个")
            print(f"{DIM}learn 编创 / learned 本地 / packages 训练计划 / install 安装 / show 贡献 / perform 表演{RST}")

def cmd_budget(a):
    from . import budget
    if a.action == "set":
        cfg = config.load_config()
        cfg.setdefault("budget", {})["daily_tokens"] = int(a.amount)
        config.save_config(cfg)
        print(f"每日零花钱设为 {int(a.amount):,} token")
        return
    u = budget.usage()
    pct = int(u["fraction"] * 100)
    bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
    print(f"今日玩耍零花钱：{u['tokens']:,} / {u['limit']:,} token  {bar} {pct}%")
    print(f"剩余 {u['remaining']:,} · 调用 {u['calls']} 次")
    if u["fraction"] >= 1.0:
        print(f"{MAG}零花钱花光啦，宠物玩不动了 🥺{RST}")
    elif u["fraction"] >= 0.8:
        print(f"{MAG}快没钱了，宠物会撒娇提醒你～{RST}")

def cmd_voxel(a):
    from .desktop import voxel_main
    voxel_main()

def cmd_welcome(a):
    """紧凑开机问候（1~2行）。宠物大图交给 fastfetch 的 logo。"""
    st = state.load()
    if not st or not st.get("genome"):
        print(f"{MAG}🐾 欢迎来到 Console Pet！{RST}运行 {BOLD}pet adopt{RST} 或 {BOLD}pet-desktop{RST} 领一只像素小伙伴回家～")
        from .life import setup_issues
        for _, _txt in setup_issues():
            print(f"{DIM}⚙️ {_txt}{RST}")
        return
    cfg = config.load_config()
    nxt = state.next_level_energy(st["level"], cfg)
    pct = min(100, int(100 * st["energy"] / nxt)) if nxt else 100
    bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
    print(f"{MAG}🐾 {st['name']}{RST} · {state.STAGE_NAMES[st['stage']]} · Lv{st['level']}  "
          f"{DIM}能量 {st['energy']:.0f}/{nxt:.0f} {bar} {pct}%{RST}")
    if a.first:
        print(f"{DIM}今天也要一起加油哦～{RST}")
    from .life import setup_issues
    for _, _txt in setup_issues():
        print(f"{DIM}⚙️ {_txt}{RST}")

def cmd_logo(a):
    from .logo import install_icons, render_logo
    from .render import print_sprite
    if a.install:
        path = install_icons()
        print(f"图标已安装（任务栏/按钮）：{path}")
    else:
        print_sprite(render_logo(32), scale=a.scale)

# ---------------- entrypoints ----------------

def main(argv=None):
    p = argparse.ArgumentParser(prog="pet", description="终端像素宠物")
    sub = p.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("hatch", help="孵化新宠物")
    h.add_argument("-d", "--desc"); h.add_argument("-p", "--photo")
    h.add_argument("-n", "--name"); h.add_argument("--now", action="store_true", help="跳过蛋阶段")
    h.add_argument("--force", action="store_true"); h.set_defaults(fn=cmd_hatch)
    s = sub.add_parser("show", help="显示宠物像素画")
    s.add_argument("--scale", type=int, default=1); s.add_argument("--frame", type=int, default=0)
    s.add_argument("--no-banner", action="store_true")
    s.add_argument("--action", default="idle", help="动作: idle/hop/walk/sleep/wave/wag/turn/eat/look/lie/sparkle/stretch/blink")
    s.add_argument("--view", default="front", choices=["front", "back", "side"], help="视角: front正面/back背面(看翅膀)/side侧面")
    s.add_argument("--closeup", choices=["face", "eyes", "wings"], help="像素特写大图: face/eyes/wings")
    s.set_defaults(fn=cmd_show)
    sub.add_parser("status", help="详细状态").set_defaults(fn=cmd_status)
    sub.add_parser("prompt", help="输出提示符段").set_defaults(fn=cmd_prompt)
    n = sub.add_parser("notify", help="显示未读留言")
    n.add_argument("--peek", action="store_true"); n.set_defaults(fn=cmd_notify)
    c = sub.add_parser("chat", help="聊天")
    c.add_argument("-c", "--continuous", action="store_true"); c.add_argument("message", nargs="*")
    c.set_defaults(fn=cmd_chat)
    w = sub.add_parser("wear", help="装扮")
    w.add_argument("item", nargs="?"); w.set_defaults(fn=cmd_wear)
    for k, help_ in (("outing", "出门串门/游玩(随机事件)"), ("play", "玩耍"), ("think", "说说想法")):
        sub.add_parser(k, help=help_).set_defaults(fn=cmd_event({"outing": "visit", "play": "play", "think": "thought"}[k]))
    frp = sub.add_parser("friends", help="宠物朋友（性格/经历/互动历史）")
    frp.add_argument("name", nargs="?", help="指定朋友看详细历史"); frp.set_defaults(fn=cmd_friends)
    sub.add_parser("diary", help="日记/大事记").set_defaults(fn=cmd_diary)
    r = sub.add_parser("rename", help="改名"); r.add_argument("name"); r.set_defaults(fn=cmd_rename)
    d = sub.add_parser("daemon", help="守护进程")
    d.add_argument("action", choices=["start", "stop", "status", "run"]); d.set_defaults(fn=cmd_daemon)
    sub.add_parser("desktop", help="桌面宠物").set_defaults(fn=cmd_desktop)
    sub.add_parser("voxel", help="体素3D可旋转预览(我的世界风格)").set_defaults(fn=cmd_voxel)
    lg = sub.add_parser("logo", help="软件图标")
    lg.add_argument("--install", action="store_true"); lg.add_argument("--scale", type=int, default=2)
    lg.set_defaults(fn=cmd_logo)
    wc = sub.add_parser("welcome", help="终端欢迎页(Logo+宠物+快速开始)")
    wc.add_argument("--first", action="store_true"); wc.set_defaults(fn=cmd_welcome)
    i = sub.add_parser("init", help="shell 集成（Windows=PowerShell / Linux=zsh）")
    i.add_argument("--install", action="store_true"); i.set_defaults(fn=cmd_init)
    sub.add_parser("tick", help="手动执行一次生活循环").set_defaults(fn=cmd_tick)
    gr = sub.add_parser("greetings", help="打招呼语（预置+可编辑）")
    gr.add_argument("rest", nargs="*")
    gr.set_defaults(fn=cmd_greetings)
    su = sub.add_parser("setup", help="配置 LLM 接入（url/协议/key/模型）")
    su.add_argument("--protocol"); su.add_argument("--base-url", dest="base_url")
    su.add_argument("--api-key", dest="api_key"); su.add_argument("--model")
    su.add_argument("--no-test", action="store_true"); su.set_defaults(fn=cmd_setup)
    lm = sub.add_parser("llm", help="LLM 状态/测试/模型列表")
    lm.add_argument("action", choices=["show","test","models"]); lm.set_defaults(fn=cmd_llm)
    ad = sub.add_parser("address", help="显示家地址"); ad.add_argument("--iface"); ad.set_defaults(fn=cmd_address)
    co = sub.add_parser("community", help="社区密钥"); co.add_argument("action", nargs="?", choices=["new","show"], default="show"); co.set_defaults(fn=cmd_community)
    iv = sub.add_parser("invite", help="生成邀请口令"); iv.add_argument("--iface"); iv.set_defaults(fn=cmd_invite)
    rs = sub.add_parser("resolve", help="反解地址"); rs.add_argument("address"); rs.set_defaults(fn=cmd_resolve)
    ph = sub.add_parser("peephole", help="猫眼验证/敲门收件箱"); ph.add_argument("invitation", nargs="?"); ph.add_argument("--knocker"); ph.set_defaults(fn=cmd_peephole)
    sub.add_parser("nearby", help="附近的宠物").set_defaults(fn=cmd_nearby)
    kn = sub.add_parser("knock", help="敲门"); kn.add_argument("invitation"); kn.add_argument("--greeting"); kn.set_defaults(fn=cmd_knock)
    dr = sub.add_parser("door", help="开门/不开"); dr.add_argument("action", choices=["open","close"]); dr.add_argument("index", type=int); dr.set_defaults(fn=cmd_door)
    vi = sub.add_parser("visit", help="串门"); vi.add_argument("address"); vi.add_argument("--message"); vi.set_defaults(fn=cmd_visit)
    ls = sub.add_parser("list", help="列出所有宠物"); ls.set_defaults(fn=cmd_list)
    sw = sub.add_parser("switch", help="切换当前宠物"); sw.add_argument("target"); sw.set_defaults(fn=cmd_switch)
    ad = sub.add_parser("adopt", help="去领养中心跟店员对话领养宠物")
    ad.add_argument("-d", "--desc"); ad.add_argument("--force", action="store_true")
    ad.set_defaults(fn=cmd_adopt)
    of = sub.add_parser("outfits", help="节日装扮库")
    of.add_argument("action", nargs="?", choices=["list", "generate"], default="list")
    of.add_argument("festival", nargs="?"); of.add_argument("count", nargs="?", type=int, default=3)
    of.set_defaults(fn=cmd_outfits)
    bu = sub.add_parser("budget", help="玩耍 token 零花钱预算")
    bu.add_argument("action", nargs="?", choices=["show", "set"], default="show")
    bu.add_argument("amount", nargs="?", type=int); bu.set_defaults(fn=cmd_budget)
    aa = sub.add_parser("actions", help="宠物自创动作")
    aa.add_argument("action", nargs="?", choices=["list", "learn", "perform", "packages", "install", "learned", "show", "contribute", "pregen"], default="list")
    aa.add_argument("name", nargs="?"); aa.set_defaults(fn=cmd_actions)
    mm = sub.add_parser("memory", help="分级情景记忆（清晰/模糊/遗忘）")
    mm.add_argument("action", nargs="?", choices=["list", "record", "recall", "forget"], default="list")
    mm.add_argument("text", nargs="?"); mm.add_argument("importance", nargs="?", type=float)
    mm.set_defaults(fn=cmd_memory)
    me = sub.add_parser("memories", help="个人纪念日记忆")
    me.add_argument("action", nargs="?", choices=["list", "add", "rm"], default="list")
    me.add_argument("name", nargs="?"); me.add_argument("month", nargs="?", type=int)
    me.add_argument("day", nargs="?", type=int); me.add_argument("type", nargs="?")
    me.set_defaults(fn=cmd_memories)
    sub.add_parser("memorial", help="国家纪念日（庄严肃穆）").set_defaults(fn=cmd_memorial)
    fe = sub.add_parser("festival", help="触发节日限定动作+邀请 [节日id]")
    fe.add_argument("name", nargs="?"); fe.set_defaults(fn=cmd_festival)
    ot = sub.add_parser("outfit", help="穿/脱节日装扮 <id|off|auto>")
    ot.add_argument("name"); ot.set_defaults(fn=cmd_outfit)
    mu = sub.add_parser("mutations", help="预兆→变异规则库")
    mu.add_argument("action", nargs="?", choices=["list", "generate"], default="list")
    mu.add_argument("count", nargs="?", type=int, default=6); mu.set_defaults(fn=cmd_mutations)
    ac = sub.add_parser("activity", help="让宠物保持静态活动 rest/tv/game/room/off")
    ac.add_argument("name", nargs="?"); ac.set_defaults(fn=cmd_activity)
    sub.add_parser("wish", help="查看宠物的小需求").set_defaults(fn=cmd_wish)
    sub.add_parser("explore", help="让宠物拿零花钱去探险找乐子").set_defaults(fn=cmd_explore)
    sub.add_parser("yes", help="答应宠物的需求").set_defaults(fn=_answer(True))
    sub.add_parser("no", help="拒绝宠物的需求").set_defaults(fn=_answer(False))
    a = p.parse_args(argv)
    a.fn(a)

def chat_main(argv=None):
    p = argparse.ArgumentParser(prog="pet_chat", description="和宠物聊天")
    p.add_argument("-c", "--continuous", action="store_true", help="连续对话")
    p.add_argument("message", nargs="*")
    a = p.parse_args(argv)
    cmd_chat(a)
