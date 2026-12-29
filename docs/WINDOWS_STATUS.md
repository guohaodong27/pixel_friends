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

## 验收记录（2026-12-29，沙箱关闭后全部完成）

- 依赖：venv + PySide6 6.12.1（清华镜像；PyPI 直连过慢）；数据已迁移 %LOCALAPPDATA%\console_pet
- 单测：53 例全过（venv Python 3.15）
- CLI：pf status / daemon start→stop / pf_chat 全通；`pf llm test` 真实网关连通（当前响应很快）
- GUI 钩子全过：
  - HOVER：悬停出按钮/气泡、移开收起（hover_pet/hover_left 截图确认）
  - MSG：10 条消息扔卡序列 10→1 一致
  - DRAFT：失焦存草稿/重开恢复
  - TYPE：点按钮输入框聚焦可打字（NOACTIVATE 切换生效，windowActive=True）
  - EDGE：按钮不出屏（x=1446+56 ≤ 1680），掩码边界正确
  - REHOVER：反复悬停显隐正常（首跑 left=True 为物理鼠标恰压按钮的瞬时现象，复测 False）
  - DRAG：拖动位移精确跟手（-120,-90），位置记忆生效
  - QUICK：真实 LLM 双气泡 + 堆叠卡片 + 摇一摇提示渲染正确（quick.png）
- Win32 窗口样式实测：TOPMOST/LAYERED/NOACTIVATE/TOOLWINDOW 全部置位，rect 铺满可用屏幕
- 单实例：双进程实测第二实例拒绝启动
- git：已装（choco），P1/P2/P3 三阶段中文提交完成

## P4 打包分发（2026-12-29 完成）
- **Windows**：PyInstaller onedir 三 exe（pf/pf-desktop/pf-chat，按 exe 名分派入口）+ Inno Setup 安装器
  （per-user 免管理员、桌面快捷方式/开机自启/PATH 可选、卸载自动退进程+清 PATH）。
  本地与 CI 产物均实测：安装→运行→卸载全链路通过。安装器约 35MB。
- **Arch**：packaging/arch/PKGBUILD（依赖系统 pyside6 + layer-shell-qt，打包编译 libpethelper.so），
  CI archlinux 容器 makepkg 出 .pkg.tar.zst；完整体验需在 KDE Arch 机器 pacman -U 实测。
- **CI**：.github/workflows/release.yml，tag v* 触发 windows+arch 构建并自动发 Release（公开仓库免费）。
- **v0.1.0 已发布**：Setup.exe / portable.zip / Arch 包。
- 关键修复：冻结版子进程走 exe 子命令（daemon-run/voxel）；全部文本 I/O 显式 UTF-8
  （Python 3.12 中文 locale 默认 GBK 会静默读档失败，3.15 默认 UTF-8 掩盖了此 bug）；
  Arch 包名 pyside6/layer-shell-qt；PKGBUILD 无 BOM；容器 makepkg 用 runuser。

## 遗留
- 终端接入待用户执行：`pf init --install`（需 CurrentUser 执行策略 RemoteSigned）
- cc-switch usage_daily_rollups 表暂为空（cc-switch 侧未生成汇总），链路已验证
- Arch 包运行时体验待 KDE Arch 机器实测；AUR 发布可选

## 数据目录统一（2026-12-29）
- 全平台统一 `~/.console_pet`（与 cc-switch 的 ~/.cc-switch 同风格，双机同步一路径）
- 一次性自动迁移：新目录无数据且旧平台路径（~/.local/share/console_pet、%LOCALAPPDATA%\console_pet）有数据 → 整体搬移；
  两边都有 → 以新为准、旧保留；搬移失败（文件占用）→ 本次回退旧目录下次再试；PET_HOME 覆盖时不迁移
- 迁移单测 4 例（LOCALAPPDATA/XDG 搬移、双存以新为准、空目录不动）

## v0.1.2 修复
- 领养中心/3D 窗口在 Windows 被埋到活动窗口后（宠物进程 NOACTIVATE 无前台权限）→
  _win_force_foreground（AttachThreadInput 绕前台锁 + HWND_TOP + 激活）并聚焦输入框；实测点击聚焦/输入正常
- 安装版补 pf_chat.exe 别名（与 pip/文档命名一致）
