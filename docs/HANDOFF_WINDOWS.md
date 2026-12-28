# 像素朋友 (Pixel Friends) — Windows 版开发交接文档

> 生成于 2026-12-28 · 基线提交 `76fbc0b`（main）· 36 例单测全过
> 本文档自包含：换机器后只需仓库 + 本文档 + 数据目录即可继续开发。

---

## 0. 项目一句话
住在终端提示符 + 桌面的像素宠物：靠 cc-switch 的 LLM 用量长大，会聊天/变异/过节/探险/交朋友，
有分级记忆（模糊化复述）、情绪轨迹因果、快捷回复偏好迎合。Python 3.11+ / PySide6，零运行时硬依赖。

## 1. 当前状态快照

| 项 | 状态 |
|---|---|
| 分支/提交 | `main` @ `76fbc0b`（无远程仓库，纯本地；换机器用 `git bundle` 或直接拷目录） |
| 单元测试 | **36 例全过**：`PYTHONPATH=src python -m unittest discover -s tests` |
| 桌面平台 | KDE Plasma Wayland（layer-shell overlay，真置顶/失焦不灰/不抢焦点） |
| 运行方式 | `systemd-run --user --unit=pf-desktop pf-desktop` + `pf-daemon start` |
| 命令 | `pet`/`pf`、`pet_chat`/`pf_chat`、`pet-daemon`、`pet-desktop`（本机是 `~/.local/bin` 包装脚本；pyproject 也注册了 entry points） |
| 代码量 | src/console_pet 约 8100 行，35 个模块 |

### 最近三次提交（本次交接的工作）
1. `a9172c7` 重构+性能：desktop.py 拆分（widgets/debug/compositor）、事件驱动层级/掩码、
   渲染两级缓存、状态/配置缓存、事件日志增量读取、空闲降帧。空闲 CPU ~4-5% → ~1.5-3%。
2. `0d631b1` 心智深化：模糊化复述、情绪轨迹因果（emotion_log）、快捷回复偏好迎合。
3. `76fbc0b` README 文档补齐。

## 2. 架构与模块地图

### 纯逻辑层（✅ Windows 直接复用，零改动）
| 模块 | 职责 |
|---|---|
| `genome.py` | 外观基因 + 变异（预兆→结果，7-15天一次，25%概率流产） |
| `sprites.py` | 程序化像素渲染（32×32 网格→RGBA）：形象/动作/场景(睡眠/圣诞/地图)/聊天按钮/特写 |
| `animation.py` | 关键帧动画导演（插值采样、心情加权、spin 视角循环） |
| `emotion.py` | 情绪(valence/arousal)×需求槽×性格三层；**emotion_log 情绪轨迹**；需求提出/回应/赌气 |
| `memory.py` | 分级记忆：清晰≥0.7→模糊≥0.35→遗忘；**模糊化复述**（数字/日期糊掉、按id稳定）；提起重固化 |
| `memories.py` | 纪念日/国家纪念日（肃穆模式）/用户时间节点学习 |
| `chat.py` | persona 提示词（注入情绪轨迹+回复偏好）、预生成快捷回复树、改口/活动解析 |
| `life.py` | 生活循环：时段(白天30min一件事/饭点猝发/深夜睡觉0对话)、探险、主动搭话 |
| `llm.py` | 后端抽象：responses/openai/anthropic/claude-cli/none；urllib 零依赖；失败静默降级 |
| `budget.py` | 每日 10M token 玩耍限额（从 LLM 响应 usage 统计） |
| `address.py` | 虚拟地址：CIDR 分层→童话地名，可逆+混淆；网友地址永不落实网 |
| `net.py` | UDP 广播发现 + HTTP 敲门/猫眼/开门（opt-in，默认关） |
| `state.py` | JSON 状态 + 文件锁（⚠️ fcntl，见 §4） |
| `events.py` | append-only 事件总线（日记/通知/聊天历史），**增量读取缓存** |
| `config.py` | 配置/路径（⚠️ 默认路径 Linux 风格，见 §4） |
| `actions.py`/`outfits.py`/`packages.py` | 自创动作/装扮提示词/动作包 |
| `voxel.py`/`voxel_model.py` | 体素 3D 建模+软件渲染（纯 Python，跨平台） |
| `usage.py` | 读 cc-switch sqlite 用量→能量（⚠️ 数据库路径，见 §4） |
| `adoption.py`/`clerk.py` | 领养中心场景/店员对话 |
| `cli.py` | 全部子命令（⚠️ daemon 启动/zsh 接入，见 §4） |
| `daemon.py` | 后台生活循环（signal.SIGTERM，Windows 基本可用） |

### 桌面层（⚠️ 需要 Windows 适配的核心）
| 模块 | 职责 | Windows 难度 |
|---|---|---|
| `desktop.py` (~1360行) | PetWindow：全屏透明层+子部件架构、拖动、悬停交互、托盘 | 中（见 §5） |
| `desktop_widgets.py` | 气泡堆叠卡片(摇晃扔卡)/快捷回复盒/像素聊天按钮 | ✅ 纯 Qt，直接复用 |
| `desktop_debug.py` | 环境变量触发的调试/截图钩子 | ✅ 复用（截图用 .grab()） |
| `compositor.py` | 后端探测：layer-shell/wayland/x11/other | 加 `windows` 分支 |
| `kwin.py` | KWin 脚本置顶/规则 | ❌ Linux 专属，Windows 跳过 |
| `libpethelper.so` | C++ LayerShellQt 桥（git 已忽略） | ❌ Windows 不需要 |
| `scripts/*.sh` | 构建/启动脚本 | ❌ Windows 用 pip entry points |

### 关键架构决策（为什么这样设计，Windows 上是否保留）
1. **全屏透明窗口 + 子部件**（不是多个小窗口）：Wayland 无法客户端定位独立窗口，所以气泡/按钮/输入框
   全是同一个全屏 layer 表面内的子 QWidget，用 `setMask(输入区域)` 让其余屏幕点击穿透。
   → **Windows 上建议保留此架构**：`setMask` 在 Windows 同样有效，改动最小；
   全屏 layered window 的开销已被帧缓存优化压到很低。也可改小窗方案，但要重做全部定位/遮挡逻辑，不推荐首版做。
2. **事件驱动层级/掩码**：`_raise_controls()`（宠物 lower < 气泡 < 控件 raise）+ `_update_mask()`
   只在布局/可见性变化时调用（12 处事件点），500ms 定时器仅兜底。→ 保留，Windows 同样适用。
3. **性能缓存链**：tick 状态缓存1s → 慢动作半帧量化 → 输入→QPixmap 缓存 → 渲染字节→QPixmap 缓存
   → 画面没变不 setPixmap。→ 保留。
4. **不抢焦点/按需键盘**：layer-shell keyboard=0/1 切换。→ Windows 用 `WS_EX_NOACTIVATE` 等价实现（§5）。
5. **失焦不变灰**：KDE 特效问题，layer-shell 豁免。→ Windows 无此问题，普通置顶窗即可。

## 3. 数据与配置迁移

### 要拷贝的数据（Linux 本机 `~/.local/share/console_pet/`）
```
state.json          # 主状态：基因/等级/情绪/记忆/朋友/装扮（核心资产！）
config.json         # 配置含 LLM key（权限600）
pets/               # 多宠物
events*.jsonl / notify*.jsonl / chat*.jsonl   # 日记/通知/聊天历史（文件名以 config.py 为准）
memories.json  mutations.json  outfits.json  greetings.json
action_packages/  sprites/  icon.png  adoption_limit.json  budget.json
```
打包：`tar czf pet_data.tgz -C ~/.local/share console_pet`
Windows 解压到 `%LOCALAPPDATA%\console_pet`，设环境变量 `PET_HOME` 指向它（config.py 已支持 PET_HOME 覆盖），
或改 config.py 默认值按平台分支。

### LLM 接入（安装时需配置，config.json 的 llm 段）
```json
{
  "llm": {
    "protocol": "responses",
    "base_url": "https://st8tp3ajl0df3n8b8l8qu.apigateway-cn-beijing.volceapi.com/v1",
    "api_key": "（密钥见数据包 console_pet_data/config.json 的 llm.api_key，勿写入仓库）",
    "model": "volcengine/deepseek-v4.1-flash",
    "vision": true,
    "timeout": 90
  }
}
```
- 协议是 **OpenAI Responses API**（`POST {base_url}/responses`），不是 chat/completions。
- 网关较慢：单次调用可能 30-150s，超时设 90s+，UI 有"回房间等待"动画兜底。
- 失败静默降级到内置口癖（llm.CANNED_*），宠物不会"死"。

### 关键配置参数（调优过的，别乱改）
- 主动对话：白天 25-35min 一件事；饭点窗口(7:30/12:00/18:00/21:00)猝发 6-9min；深夜 23-7 点睡觉 0 对话
- 变异：7-15 天一次，2% 检查概率，25% 流产率，预兆成熟 24-72h
- 升级：energy = cc-switch (input+output+0.1*cache)/1000；`energy_per_level_sq=15`（平方曲线）
- 玩耍预算：每日 10M token

## 4. 平台依赖代码清单（Windows 必改项，按优先级）

| # | 位置 | 问题 | Windows 方案 |
|---|---|---|---|
| 1 | `state.py:3,61` | `fcntl.flock` 文件锁 | `msvcrt.locking(f.fileno(), LK_LOCK, 1)` 分支；或跨平台锁文件(O_CREAT\|O_EXCL+重试) |
| 2 | `config.py:6` | 数据目录 `~/.local/share/console_pet` | `sys.platform=="win32"` → `%LOCALAPPDATA%/console_pet`（PET_HOME 覆盖已支持） |
| 3 | `config.py:13` | cc-switch 库 `~/.cc-switch/cc-switch.db` | Windows cc-switch 在 `%APPDATA%/cc-switch/`；已有 `PET_CCSWITCH_DB` 环境变量覆盖 |
| 4 | `cli.py:344` | daemon 启动 `start_new_session=True` | Windows 用 `creationflags=DETACHED_PROCESS\|CREATE_NEW_PROCESS_GROUP` |
| 5 | `cli.py:351` | `os.kill(pid, SIGTERM)` | Windows 上 SIGTERM≈TerminateProcess，可用；优雅退出可改 taskkill /pid |
| 6 | `cli.py:394-406` | `pet init --install` 写 ~/.zshrc | 新增 PowerShell profile 分支（$PROFILE，prompt 函数包装）；shell/ 下加 .ps1 |
| 7 | `address.py:190` | 网络探测 `ip -j addr` | 已有三级回退(ip→ifconfig→socket/24估算)；建议加 `Get-NetIPAddress` PowerShell 拿真实前缀 |
| 8 | `desktop.py:15-140` | platform_tweaks/KWin/libpethelper | Windows 分支全部跳过（见 §5） |
| 9 | `desktop_widgets.py:39,107` | 调试日志写 /tmp | `tempfile.gettempdir()` |
| 10 | `compositor.py` | detect() 无 windows | 加 `if sys.platform=="win32": return "windows"` |
| 11 | `net.py` | UDP 广播+HTTP | 代码跨平台；首次运行 Windows 防火墙弹窗需允许（专用网络） |

## 5. Windows 桌面移植方案（推荐路线）

### 窗口方案：保留全屏透明+子部件架构
```python
# compositor.detect() == "windows" 时：
w.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
w.setAttribute(Qt.WA_TranslucentBackground)   # Windows 自动 WS_EX_LAYERED 逐像素alpha
w.showFullScreen()                            # 或 setGeometry(屏幕几何)
w.setMask(输入区域)                            # 现有 _update_mask 逻辑直接工作
```
- `Qt.Tool` → 无任务栏按钮；托盘 QSystemTrayIcon 照常（现有代码）。
- **置顶**：WindowStaysOnTopHint 在 Windows 是真置顶（含大多数全屏应用之上），无需 KWin 那套。
- **不抢焦点**（对应 layer-shell keyboard=0）：
  ```python
  import ctypes
  GWL_EXSTYLE, WS_EX_NOACTIVATE = -20, 0x08000000
  hwnd = int(w.winId())
  u = ctypes.windll.user32
  u.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) | WS_EX_NOACTIVATE)
  ```
  `set_layer_keyboard(win, 1)` 的 Windows 等价 = 去掉 NOACTIVATE + SetForegroundWindow；
  0 = 加回 NOACTIVATE。把这两个函数改成按 compositor 后端分派即可，调用点不用动。
- **拖动**：现有客户端移动（pet_col.move + _place_overlays）直接可用，无需 startSystemMove。
- **DPI**：Qt6 自动缩放；SCALE=5 的像素放大在高 DPI 下注意 devicePixelRatio（像素风允许整数倍缩放）。
- **失焦变灰**：Windows 无此 KDE 特效，不需要任何处理。
- **voxel_main / AdoptionDialog**：已是普通窗口，Windows 直接可用（去掉 layer-shell 调用即可）。

### 建议实施顺序
- **P1 核心跑通**（半天）：§4 的 1-5 项 → `pip install -e ".[desktop]"`（venv 内，PySide6 走 pip，
  Windows 不需要系统 Qt）→ `pf hatch -d "..."` / `pf daemon start` / `pf status` 全通。
- **P2 桌面窗口**（1-2天）：compositor windows 分支 + §5 窗口方案 + NOACTIVATE 切换 + 托盘。
  验收：悬停出按钮/气泡、移开收起、点击输入可打字、点别处失焦存草稿、拖动跟手、置顶不灰。
- **P3 终端接入**（半天）：PowerShell prompt（参考 shell/console_pet.zsh 的 precmd 逻辑：
  `pet notify` 刷事件 + `pet show` 出提示符段）；address 真实前缀；cc-switch 路径。
- **P4 打包分发**（可选）：PyInstaller onefile/onedir；开机自启（启动文件夹快捷方式或任务计划）。

### 安装命令（Windows 新机器）
```powershell
git clone <仓库> ; cd console_pet
python -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -e ".[desktop]"        # PySide6 从 pip 装，无需系统 Qt
$env:PET_HOME="$env:LOCALAPPDATA\console_pet"   # 解压迁移数据到这里
pf setup                           # 或直接写 config.json 的 llm 段（见 §3）
pf hatch -d "想要什么样的宠物"       # 或迁移旧数据则跳过
pf daemon start ; pf-desktop
```

## 6. 设计不变量（踩坑换来的，Windows 上别回退）

### 交互
- **只有悬停宠物才显示**：聊天按钮/气泡/快捷回复；移开 600ms 收起（鼠标在按钮上则保留）。
- 聊天按钮是**像素椭圆气泡+实心三角尾巴**（sprites.render_chat_icon），左右侧尾巴朝向自适应；不用 emoji。
- 气泡：每条一个消息；堆叠视觉上限 3 层（向右下错位露边缘，不显下层文字）；完整消息列表上限 100，
  **摇晃扔卡**看下一条（2次方向反转+16px幅度，往哪晃往哪飞，速度随摇晃速度）；最后一条扔完直接消失，
  **不显示"没有消息了"**。
- 快捷回复**预生成树**（chat.reply 的 quick_tree）：点击零延迟零 LLM 调用；最后一条消息永远是宠物的话，
  不回显用户点击/输入。
- 输入框：失焦自动隐藏+保存草稿，重开恢复；点击聊天按钮直接聚焦可打字。
- 右键菜单是宠物旁的小悬浮菜单（不是全屏）。
- 拖动 vs 点击：按下/释放位移 ≥5px 算拖动（记位置），否则点击=钉住/收起。

### 行为
- 安静陪伴为主：idle 主导久持，跳跃类极少；深夜睡觉场景（床+窗+打呼噜）；等待 LLM 播"回房间"。
- 心情不直接显示/不直说，用语气小动作口是心非流露；国家纪念日肃穆模式（不卖萌不蹦跳）。
- 变异有预兆（"后背痒痒的"→翅膀），7-15天节奏，不是必选。
- 记忆：模糊层细节真丢（稳定模糊），遗忘层只给线索；提起重固化。
- 情绪：LLM 拿 48h 轨迹因果而非瞬时值；快捷回复至少 1 个贴合用户偏好。

### 性能
- 层级/掩码事件驱动（布局变化点全覆盖，漏一处就会遮挡/裁切 bug 复发）；500ms 兜底。
- 画面没变不 setPixmap（QLabel 同图也会触发整层重绘）；慢动作 200ms/tick+半帧量化。
- events.read_all 增量读取（日志会无限增长，全量重解析曾是 CPU 大头）。

## 7. 测试清单与调试钩子

### 单元测试（36 例，跨平台，Windows 直接跑）
```
PYTHONPATH=src python -m unittest discover -s tests
```
| 文件 | 覆盖 |
|---|---|
| tests/test_pure.py (8) | genome 种子确定性/变异幂等；sprites 尺寸/尾巴朝向；address 编解码往返/虚拟地址不落实网；budget |
| tests/test_alive.py (7) | 情绪初始化/cheer/衰减/心情标签；记忆记录/回忆/强化/分级 |
| tests/test_events.py (6) | 事件增量读取(追加/半行/截断/返回副本)；配置 mtime 缓存 |
| tests/test_mind.py (11+4) | 模糊化(细节丢失/稳定/遗忘不泄露/重固化)；情绪轨迹(因果/节流/漂移)；偏好(分类/计数/策略/persona集成) |

### GUI 调试钩子（desktop_debug.py，环境变量触发，.grab() 截图跨平台）
| 环境变量 | 验证内容 |
|---|---|
| `PET_DESKTOP_HOVER_TEST=1` | 悬停出按钮/气泡、移开收起（存 /tmp/hover_*.png） |
| `PET_DESKTOP_MSG_TEST=1` | 10条消息逐条扔卡计数一致 |
| `PET_DESKTOP_DRAFT_TEST=1` | 输入失焦存草稿/重开恢复 |
| `PET_DESKTOP_TYPE_TEST=1` | 点按钮后输入框聚焦可打字 |
| `PET_DESKTOP_EDGE_TEST=1` | 按钮不出屏/掩码边界 |
| `PET_DESKTOP_REHOVER_TEST=1` | 反复悬停按钮显隐 |
| `PET_DESKTOP_QUICK_TEST=1` | 真实 LLM 对话+快捷回复 |
| `PET_PERF_PROBE=/tmp/perf.txt` | 12秒 cProfile 采样 |
| `PET_DEBUG_BOUNDS=1` | 绘制悬停判定/掩码/精灵边界 |
| `PET_BUBBLE_DEBUG=1` | 气泡消息/扔卡日志 |
| `PET_VOXEL_SCREENSHOT=...` | 3D 预览截图 |

### 已知坑
- 桌面宠物**单实例**：重复启动会出各种诡异 bug（先杀旧进程）。
- `pkill -f` 会匹配到自己的 shell → 用 `ps|grep|awk|kill`。
- Wayland 截图用 spectacle（Linux 专属）；Windows 用 .grab() 钩子即可。
- LLM 网关慢（30-150s），测试脚本耐心等；失败降级口癖是正常路径不是 bug。
- 气泡/按钮曾是独立窗口→Wayland 定位跑到左上角；**已合并为子部件，别改回独立窗口**。

## 8. 遗留与后续方向
- 功能收敛：节日/装扮已够多，继续做深"像活的"（记忆模糊化/情绪轨迹/偏好已做第一批）。
- 可深化：宠物记住用户作息主动适应；偏好→主动话题选择；记忆模糊化用于主动回忆（目前只影响对话复述）。
- Windows 特有：开机自启、防火墙提示文案、高 DPI 整数倍缩放、PyInstaller 打包。
- 无远程 git 仓库：建议 push 到私有仓库（GitHub/Gitee）方便双机同步；注意 config.json 含 key 不要进仓库
  （数据目录本来就在仓库外）。

## 9. 换机器操作清单
```bash
# Linux 旧机器：
cd ~/huawei/console_pet
git bundle create /tmp/pixel_friends.bundle --all     # 或直接拷整个目录
tar czf /tmp/pet_data.tgz -C ~/.local/share console_pet
# 拷贝 pixel_friends.bundle + pet_data.tgz + 本文档到新机器

# Windows 新机器：
git clone pixel_friends.bundle console_pet
# 解压 pet_data.tgz 到 %LOCALAPPDATA%\console_pet
# 按 §5 P1→P4 顺序开发
```
