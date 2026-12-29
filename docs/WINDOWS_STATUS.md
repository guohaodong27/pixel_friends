# Windows 移植进度（2026-12-28）

> 交接文档 HANDOFF_WINDOWS.md §5 路线实施记录。基线 36 例 → 现 53 例全过。

## 已完成（代码 + 可在沙箱内验证的部分）

### P1 核心跑通 ✅
- `state.py`：fcntl → win32 分支 msvcrt.locking（锁文件首字节，LK_LOCK 重试等待，语义对齐 flock）
- `config.py`：`_default_data_dir()` win32 → `%LOCALAPPDATA%/console_pet`；
  `_default_ccswitch_db()` win32 候选 `%APPDATA%/cc-switch/` 与 `~/.cc-switch/`（本机实测库在后者），存在优先
- `cli.py`：`_pid_alive()` win32 用 OpenProcess+GetExitCodeProcess（os.kill 非 CTRL 信号会真杀进程）；
  daemon start 用 DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP；stop 走 daemon.stop 标记文件优雅退出（3s 超时强杀兜底）
- `daemon.py`：SIGBREAK 注册 + 每秒检查停止标记；启动时清残留标记
- `usage.py`：sqlite URI 用 as_posix()（Windows 盘符反斜杠）
- 实测：`pf status`（奶团子 Lv3 数据完整）/ `daemon start→status→stop` / `pf_chat`（断网降级口癖=正常路径）全通

### P2 桌面窗口 ✅（代码完成，GUI 钩子待装 PySide6 后跑）
- `compositor.py`：detect() 加 windows 分支 + describe
- `desktop.py`：
  - win32 窗口标志 `Qt.Tool|Frameless|StaysOnTop` + WA_TranslucentBackground，move(屏幕原点) 铺满；
    **保留全屏透明+子部件+事件驱动 setMask 架构，未动任何交互/缓存逻辑**
  - `_win_noactivate()`：WS_EX_NOACTIVATE 切换 = layer-shell keyboard 0/1 等价；
    `set_layer_keyboard` 按后端分派（调用点零改动）；configure_layer_shell/set_layer_margins win32 短路
  - `_single_instance_guard()`：命名互斥体单实例（重复启动直接退出）
  - /tmp 调试日志 → tempfile.gettempdir()（desktop/widgets/debug 共 15 处）
- KWin/libpethelper/scripts 未移植（按交接要求跳过）

### P3 终端接入 ✅
- `cli.py`：PS_SNIPPET + `_init_powershell()`（$PROFILE.CurrentUserAllHosts，幂等追加，VT 转义启用）；
  `pet init --install` win32 自动分派；shell/console_pet.ps1 同步提供
- `address.py`：probe() win32 加 Get-NetIPAddress（真实前缀）→ ipconfig 解析回退（合法掩码校验，中英文系统均可）→ socket；
  子进程输出按 OEM 编码解码（Python 3.15 默认 UTF-8 模式）
- 实测：PowerShell 提示符 `🐾奶团子·Lv3 PS ...>` + notify 留言 + welcome 全通

### 测试
- `tests/test_windows.py` 新增 17 例：平台路径/文件锁互斥/pid 探测/停止标记/compositor/地址解析/PS 接入幂等/单实例
- `PYTHONPATH=src python -m unittest discover -s tests` → **53 例全过**

## 环境受限未完成（需在普通终端操作）
本会话沙箱断网、禁写工作区外、无 git：
1. **安装依赖**：跑包根 `setup_windows.ps1`（数据迁移到 %LOCALAPPDATA%\console_pet + venv pip install -e ".[desktop]"）
2. **GUI 验收**：装好后跑 `run_gui_checks.ps1`（HOVER/MSG/DRAFT/TYPE/EDGE/REHOVER 钩子，截图在 %TEMP%）
3. **git 提交**：本机无 git（可 `choco install git`），装好后按阶段补中文提交
4. **终端接入**：`pf init --install`；若执行策略 Restricted 需 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
5. P4（PyInstaller/自启）未开始（可选项）

## 备注
- cc-switch 的 usage_daily_rollups 表当前为空（cc-switch 侧尚未生成汇总），读取链路已验证可达
- LLM 网关在本会话不可达（沙箱断网），pf_chat 走内置口癖降级；装好环境后真实对话待验
