"""打包统一入口：按 exe 文件名分派（pf=CLI / pf-desktop=桌面 / pf-chat=聊天）。"""
import os, sys
b = os.path.basename(sys.executable).lower()
if b.startswith("pf-desktop"):
    from console_pet.__main__ import desktop_entry
    desktop_entry()
elif b.startswith(("pf-chat", "pf_chat")):
    from console_pet.cli import chat_main
    chat_main()
else:
    from console_pet.__main__ import main
    main()
