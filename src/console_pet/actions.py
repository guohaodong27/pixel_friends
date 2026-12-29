"""宠物自主编创新动作：LLM 在姿势参数空间内"编舞"，学会后炫耀并邀玩。"""
from __future__ import annotations
import os, time, uuid
from . import config, state

EYES = ["dot", "sparkle", "happy", "sleepy", "closed"]
MOUTH = ["w", "smile", "o"]

def _clamp_seq(seq, lo, hi, default):
    if not isinstance(seq, list) or not seq:
        return default
    out = []
    for v in seq[:4]:
        try:
            out.append(max(lo, min(hi, float(v))))
        except Exception:
            out.append(default[0])
    return out or default

def validate(o: dict) -> dict | None:
    from .sprites import PROP_KEYS
    if not o or not o.get("name"):
        return None
    a = {"id": uuid.uuid4().hex[:6], "name": str(o["name"])[:12],
         "desc": str(o.get("desc", ""))[:40], "learned_at": state.now(),
         "eyes": o.get("eyes") if o.get("eyes") in EYES else None,
         "mouth": o.get("mouth") if o.get("mouth") in MOUTH else None,
         "dy": _clamp_seq(o.get("dy"), -6, 4, [0, 1]),
         "dx": _clamp_seq(o.get("dx"), -4, 4, [0]),
         "sy": _clamp_seq(o.get("sy"), 0.6, 1.3, [1.0]),
         "eye_shift": max(-3, min(3, int(o.get("eye_shift", 0) or 0))),
         "tail_dx": max(-3, min(3, int(o.get("tail_dx", 0) or 0))),
         "props": [p for p in (o.get("props") or []) if p in PROP_KEYS][:3]}
    return a

def generate_action(st: dict) -> dict | None:
    from . import llm
    from .sprites import PROP_KEYS
    prompt = (
        "你是一只可爱的像素宠物，要自己编创一个好玩的新动作（会表演给用户看）。"
        "用以下参数描述2~4帧动画：\n"
        f"- eyes: {EYES}\n- mouth: {MOUTH}\n"
        "- dy: 竖直位移序列(负=跳起,如[0,-3,-4,-1])\n- dx: 水平位移序列\n"
        "- sy: 纵向缩放序列(0.6~1.3,挤压拉伸)\n"
        f"- props: 特效/道具(从{PROP_KEYS}选,如stars冒星/arm挥手/wag摇尾)\n"
        "- eye_shift: 眼睛左右看(-3~3)\n- tail_dx: 尾巴摆动\n"
        "动作要可爱、有表现力、适合炫耀。严格只输出 JSON："
        '{"name":"动作名","desc":"一句话描述","eyes":"happy","mouth":"w","dy":[0,-3,-4,-1],'
        '"dx":[0],"sy":[1,1,0.9,1],"props":["stars"],"eye_shift":0,"tail_dx":0}'
    )
    obj = llm.ask_json(prompt)
    a = validate(obj)
    if a:
        lst = st.setdefault("learned_actions", [])
        lst.append(a)
        if len(lst) > 20:
            del lst[0]
    return a

def get_action(st: dict, aid: str) -> dict | None:
    for a in st.get("learned_actions", []):
        if a["id"] == aid or a["name"] == aid:
            return a
    return None

RECIPE_KEYS = ("eyes", "mouth", "dy", "dx", "sy", "props", "eye_shift", "tail_dx")

def current_action(st: dict):
    """当前正在炫耀/播放的动作对象：自创→配方dict，内置→str；无则None。
    2D桌面与3D预览共用，保证两边播同一个动作。"""
    so = st.get("showing_off")
    if not so or state.now() >= st.get("showing_off_until", 0):
        return None
    if isinstance(so, dict):
        return so
    return get_action(st, so) or so

def repertoire(st: dict) -> list:
    """宠物可用动作：内置 + 已安装训练计划包 + 本地自创。返回 (名称, 动作) 列表。"""
    from . import packages
    from .sprites import ACTIONS
    out = [(a, a) for a in ACTIONS]                 # 内置（字符串）
    for a in packages.installed_actions():          # 训练计划包（配方）
        out.append((a["name"], a))
    for a in st.get("learned_actions", []):         # 本地自创（配方）
        out.append((a["name"], a))
    return out

def contribute(action: dict, st: dict) -> dict:
    """把本地自创动作贡献到官方仓库：导出贡献文件；配置 git 仓库则建分支提交并发起 PR/MR。"""
    import subprocess, shutil
    name = action["name"]
    recipe = {k: action[k] for k in RECIPE_KEYS if k in action}
    contrib = {"name": name, "desc": action.get("desc", ""), "recipe": recipe,
               "contributor": st.get("name", "anonymous"), "ts": state.now()}
    cdir = config.DATA_DIR / "contributions"
    cdir.mkdir(parents=True, exist_ok=True)
    cfile = cdir / f"{name}.json"
    cfile.write_text(__import__("json").dumps(contrib, ensure_ascii=False, indent=1), encoding="utf-8")
    result = {"file": str(cfile), "mode": "export", "pr": None}

    repo = config.load_config().get("action_repo", {})
    path = repo.get("path", "")
    if repo.get("mode") == "git" and path and os.path.isdir(path):
        def git(*args):
            return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True)
        branch = f"pet-action-{name}"
        git("checkout", "-b", branch)
        dest = os.path.join(path, "community", f"{name}.json")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy(str(cfile), dest)
        git("add", dest)
        subprocess.run(["git", "-C", path, "-c", "user.name=console-pet",
                        "-c", "user.email=pet@console.local", "commit", "-m",
                        f"feat(action): 新增宠物动作「{name}」（来自 {contrib['contributor']}）"],
                       capture_output=True, text=True)
        result["mode"] = "git"; result["branch"] = branch
        remote = repo.get("remote", "origin")
        platform = repo.get("platform", "github")
        push = git("push", "-u", remote, branch)
        if push.returncode == 0:
            title = f"新增宠物动作：{name}"
            body = f"由宠物「{contrib['contributor']}」自创并贡献。\n{action.get('desc','')}"
            if platform == "gitlab" and shutil.which("glab"):
                pr = subprocess.run(["glab", "mr", "create", "--source-branch", branch,
                                     "--title", title, "--description", body, "--yes"],
                                    cwd=path, capture_output=True, text=True)
                result["pr"] = pr.stdout.strip() or pr.stderr.strip()
            elif shutil.which("gh"):
                pr = subprocess.run(["gh", "pr", "create", "--head", branch,
                                     "--title", title, "--body", body],
                                    cwd=path, capture_output=True, text=True)
                result["pr"] = pr.stdout.strip() or pr.stderr.strip()
    return result

def learn_from_friend(st: dict, friend_name: str) -> dict | None:
    """通过交流向其他宠物学一个动作（本地自创，标注来源）。"""
    a = generate_action(st)
    if a:
        a["source"] = f"从{friend_name}学的"
        for x in st.get("learned_actions", []):
            if x["id"] == a["id"]:
                x["source"] = a["source"]
    return a

def modify_action(st: dict, action: dict, request: str) -> dict | None:
    """按用户描述修改动作配方（如'跳更高''转圈''更可爱'）。"""
    from . import llm
    cur = {k: action.get(k) for k in RECIPE_KEYS}
    nl = chr(10)
    prompt = (
        f"现有像素宠物动作配方：{cur}。用户希望：{request}。" + nl +
        "据此调整配方（dy负值=跳高, dx左右, sy缩放, eyes/mouth表情, props特效如stars/arm, eye_shift, tail_dx）。" + nl +
        '保持动作名不变。严格只输出 JSON 配方：{"eyes":"happy","mouth":"w","dy":[0,-3],"dx":[0],"sy":[1],"props":["stars"],"eye_shift":0,"tail_dx":0}'
    )
    obj = llm.ask_json(prompt)
    new = validate(obj)
    if not new:
        return None
    new["name"] = action["name"]
    new["desc"] = f"{action.get('desc','')}（按用户意见调整）"
    new["source"] = action.get("source", "")
    for i, x in enumerate(st.get("learned_actions", [])):
        if x["id"] == action["id"]:
            new["id"] = action["id"]
            st["learned_actions"][i] = new
            return new
    return None

def pregen(st: dict, n: int = 4) -> int:
    """预先编创一批本地动作备用（说到即可表演，无需临时准备）。"""
    cnt = 0
    for _ in range(n):
        if generate_action(st):
            cnt += 1
    return cnt
