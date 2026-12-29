"""桌面宠物调试/截图钩子（仅环境变量触发）。从 desktop.main 抽离，主文件聚焦生产逻辑。"""
from __future__ import annotations
import os, sys, tempfile, time
from PySide6.QtCore import Qt, QTimer, QPoint


def install_hooks(w, app):
    """按环境变量安装一次性调试/截图钩子。w=PetWindow, app=QApplication。"""
    if os.environ.get("PET_BUBBLE_SHOT"):
        def _bs():
            w.bubble_win.set_messages(["嘿嘿，还不错哦～", "就是有点想你了 (｡•́︿•̀｡)", "你在忙什么呀？"], "right")
            w.bubble_win.move(50, 50); w.bubble_win.show()
            QTimer.singleShot(600, lambda: (w.bubble_win.grab().save(os.environ["PET_BUBBLE_SHOT"]), app.quit()))
        QTimer.singleShot(1000, _bs)
    if os.environ.get("PET_DESKTOP_GEOM_TEST"):
        def _geom():
            w.move(50, 50)
            def _b():
                p0 = w.sprite.mapToGlobal(QPoint(0, 0))
                w.enterEvent(None)
                def _a():
                    p1 = w.sprite.mapToGlobal(QPoint(0, 0))
                    ok = (p0.x(), p0.y()) == (p1.x(), p1.y())
                    print(f"sprite before=({p0.x()},{p0.y()}) after=({p1.x()},{p1.y()}) "
                          f"{'✓ 位置不变' if ok else '✗ 偏移'}")
                    app.quit()
                QTimer.singleShot(400, _a)
            QTimer.singleShot(300, _b)
        QTimer.singleShot(1200, _geom)

    if os.environ.get("PET_DESKTOP_WAIT"):
        def _wait():
            w.send("给我讲个长一点的故事吧")
            QTimer.singleShot(300, lambda: (w.grab().save(os.environ["PET_DESKTOP_WAIT"]), app.quit()))
        QTimer.singleShot(1200, _wait)
    if os.environ.get("PET_DESKTOP_ADOPT"):
        def _ad():
            w.open_adopt()
            d = w._adopt_dialog
            d.input.setText("一只薄荷绿的小恐龙，背上有小刺")
            d.generate()
            QTimer.singleShot(800, lambda: (d.grab().save(os.environ["PET_DESKTOP_ADOPT"]), app.quit()))
        QTimer.singleShot(1200, _ad)
    if os.environ.get("PET_DESKTOP_HOVER_TEST"):
        def _mv(gx, gy):
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QEvent.MouseMove, QPointF(gx, gy), QPointF(gx, gy),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.mouseMoveEvent(ev)
        def _seq():
            sp = w.sprite.mapTo(w, QPoint(0, 0))
            cx, cy = sp.x() + w.sprite.width() // 2, sp.y() + w.sprite.height() // 2
            _mv(50, 50)
            def _s1():
                w.grab().save((os.path.join(tempfile.gettempdir(), "hover_empty.png")))
                _mv(cx, cy)
                def _s2():
                    w.grab().save((os.path.join(tempfile.gettempdir(), "hover_pet.png")))
                    _mv(50, 50)
                    def _s3():
                        w.grab().save((os.path.join(tempfile.gettempdir(), "hover_left.png")))
                        app.quit()
                    QTimer.singleShot(1400, _s3)
                QTimer.singleShot(700, _s2)
            QTimer.singleShot(400, _s1)
        QTimer.singleShot(1500, _seq)
    if os.environ.get("PET_DESKTOP_DRAFT_TEST"):
        def _dt():
            w.toggle_input()
            w.input.setText("草稿内容abc")
            print("open: visible=", w.input.isVisible(), "text=", w.input.text(), flush=True)
            w._focus_changed(w.input, None)   # 模拟点击别处失焦
            print("after focus loss: visible=", w.input.isVisible(), "draft=", repr(w._input_draft), flush=True)
            w.toggle_input()                  # 重新打开
            print("reopen: visible=", w.input.isVisible(), "restored=", repr(w.input.text()), flush=True)
            app.quit()
        QTimer.singleShot(1500, _dt)
    if os.environ.get("PET_DESKTOP_MSG_TEST"):
        def _mt():
            for i in range(10):
                w.add_message(f"消息{i+1}", "pet")
            print("total=", len(w._messages), "unread=", w.unread, "front=", w.bubble_win.label.text(), flush=True)
            seen = [w.bubble_win.label.text()]
            for _ in range(9):
                w._pop_front_message()
                seen.append(w.bubble_win.label.text() if w.bubble_win.isVisible() else "(empty)")
            print("shake sequence=", seen, flush=True)
            print("final unread=", w.unread, "visible=", w.bubble_win.isVisible(), flush=True)
            app.quit()
        QTimer.singleShot(1500, _mt)
    if os.environ.get("PET_DESKTOP_QUICK_TEST"):
        def _qt():
            w.send("你在干嘛呀")
            def _done():
                print("typed msgs=", w._messages, "front=", repr(w.bubble_win.label.text()), flush=True)
                w.grab().save((os.path.join(tempfile.gettempdir(), "quick.png")))
                QTimer.singleShot(300, app.quit)
            QTimer.singleShot(7000, _done)
        QTimer.singleShot(1500, _qt)
    if os.environ.get("PET_DESKTOP_TYPE_TEST"):
        def _tt():
            from PySide6.QtTest import QTest
            w.icon.click()
            def _g():
                print("input visible=", w.input.isVisible(), "hasFocus=", w.input.hasFocus(),
                      "windowActive=", w.isActiveWindow(), flush=True)
                w.input.insert("你好呀")   # 模拟输入内容
                print("typed text=", repr(w.input.text()), "focus=", w.input.hasFocus(), flush=True)
                app.quit()
            QTimer.singleShot(800, _g)
        QTimer.singleShot(1500, _tt)
    if os.environ.get("PET_DESKTOP_EDGE_TEST"):
        def _et():
            w.enterEvent(None)
            def _g():
                print("W=", w.width(), "pet_col=", w.pet_col.geometry(),
                      "sprite_w=", w.sprite.width(), "icon=", w.icon.geometry(),
                      "mask_bbox=", w.mask().boundingRect(), flush=True)
                w.grab().save((os.path.join(tempfile.gettempdir(), "edge.png")))
                app.quit()
            QTimer.singleShot(700, _g)
        QTimer.singleShot(1500, _et)
    if os.environ.get("PET_DESKTOP_REHOVER_TEST"):
        def _rh():
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            def mv(x, y):
                ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), QPointF(x, y),
                                 Qt.NoButton, Qt.NoButton, Qt.NoModifier)
                w.mouseMoveEvent(ev)
            w.enterEvent(None)
            print("hover1: icon=", w.icon.isVisible(), flush=True)
            mv(5, 5)
            def _s2():
                print("left: icon=", w.icon.isVisible(), flush=True)
                w.enterEvent(None)   # 再次碰到宠物
                print("hover2: icon=", w.icon.isVisible(), flush=True)
                app.quit()
            QTimer.singleShot(900, _s2)
        QTimer.singleShot(1500, _rh)
    if os.environ.get("PET_DESKTOP_LEAVE_TEST"):
        def _lt():
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            w.enterEvent(None)
            w.pinned = True   # 即使钉住，移出也应收起按钮
            print("hover: icon=", w.icon.isVisible(), flush=True)
            ev = QMouseEvent(QEvent.MouseMove, QPointF(5, 5), QPointF(5, 5),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.mouseMoveEvent(ev)   # 移到空白处
            def _g():
                from PySide6.QtGui import QCursor
                pos = w.mapFromGlobal(QCursor.pos())
                print("left(pinned): icon=", w.icon.isVisible(), "pet_hover=", w._pet_hover,
                      "cursor_local=", pos, "icon_geom=", w.icon.geometry(),
                      "over_icon=", w.icon.geometry().contains(pos), flush=True)
                app.quit()
            QTimer.singleShot(900, _g)
        QTimer.singleShot(1500, _lt)
    if os.environ.get("PET_DESKTOP_INPUT_TEST"):
        def _it():
            w.enterEvent(None)
            w.icon.click()          # 模拟点击聊天按钮
            def _g():
                print("input visible=", w.input.isVisible(), "geom=", w.input.geometry(),
                      "icon=", w.icon.geometry(), "bubble=", w.bubble_win.isVisible(),
                      "bubble_geom=", w.bubble_win.geometry(), flush=True)
                w.grab().save((os.path.join(tempfile.gettempdir(), "input_test.png")))
                app.quit()
            QTimer.singleShot(600, _g)
        QTimer.singleShot(1500, _it)
    if os.environ.get("PET_DESKTOP_PROACTIVE"):
        def _p():
            from console_pet import events
            events.notify("chat", "爸爸你在忙什么呀？", ["在忙呢", "陪你玩"])
            w.poll_files()
            def _g1():
                print("no-hover: bubble=", w.bubble_win.isVisible(), "icon=", w.icon.isVisible(),
                      "unread=", w.unread, flush=True)
                w._pet_hover_start()
                def _gh():
                    print("hover: bubble=", w.bubble_win.isVisible(), "icon=", w.icon.isVisible(), flush=True)
                    w.grab().save((os.path.join(tempfile.gettempdir(), "pro_hover.png")))
                    w.leaveEvent(None)
                    w.maybe_hide()
                    def _g2():
                        print("after-leave: bubble=", w.bubble_win.isVisible(), "icon=", w.icon.isVisible(), flush=True)
                        app.quit()
                    QTimer.singleShot(900, _g2)
                QTimer.singleShot(500, _gh)
            QTimer.singleShot(500, _g1)
        QTimer.singleShot(1500, _p)
    if os.environ.get("PET_DESKTOP_SHAKE_LAST"):
        def _bmv(x, y):
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), QPointF(x, y),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.bubble_win.mouseMoveEvent(ev)
        def _seq():
            w._messages = ["最后一条：晚安～"]
            w._show_bubble_side(w._messages)
            bw = w.bubble_win
            import itertools
            xs = itertools.cycle([5, 30, 55, 30])
            t_end = time.time() + 2.5
            def _step():
                if time.time() < t_end:
                    if bw.isVisible():
                        _bmv(bw.bx + next(xs), bw.by + bw.bh // 2)
                    QTimer.singleShot(40, _step)
                else:
                    print("end: visible=", bw.isVisible(), "msgs=", w._messages, flush=True)
                    w.grab().save((os.path.join(tempfile.gettempdir(), "last_t0.png")))
                    def _late():
                        print("late: visible=", bw.isVisible(), flush=True)
                        w.grab().save((os.path.join(tempfile.gettempdir(), "last_late.png")))
                        app.quit()
                    QTimer.singleShot(2200, _late)
            QTimer.singleShot(1200, _step)
        QTimer.singleShot(1000, _seq)
    if os.environ.get("PET_DESKTOP_SHAKE_TEST"):
        def _bmv(x, y):
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), QPointF(x, y),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.bubble_win.mouseMoveEvent(ev)
        def _seq():
            w._messages = ["第一条：今天天气不错", "第二条：想你了", "第三条：你在忙什么呀？"]
            w.last_quick = ["摸摸头", "我也想你", "在忙呢"]
            w._show_bubble_side(w._messages)
            bw = w.bubble_win
            def _hover():
                _bmv(bw.bx + bw.bw // 2, bw.by + bw.bh // 2)
                w.grab().save((os.path.join(tempfile.gettempdir(), "shake_hover.png")))
                xs = [10, 60, 110, 60, 10, 60, 110, 60, 10, 60, 110]
                def _step(i=0):
                    if i < len(xs):
                        _bmv(bw.bx + xs[i], bw.by + bw.bh // 2)
                        QTimer.singleShot(40, lambda: _step(i + 1))
                    else:
                        def _poll():
                            if bw._throwing:
                                QTimer.singleShot(150, lambda: w.grab().save((os.path.join(tempfile.gettempdir(), "shake_fly.png"))))
                                QTimer.singleShot(700, lambda: (w.grab().save((os.path.join(tempfile.gettempdir(), "shake_after.png"))), app.quit()))
                            else:
                                QTimer.singleShot(30, _poll)
                        _poll()
                QTimer.singleShot(300, _step)
            QTimer.singleShot(1200, _hover)
        QTimer.singleShot(1000, _seq)
    if os.environ.get("PET_DESKTOP_DRAG_TEST"):
        def _drag():
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            p0 = w.pet_col.pos()
            sp = w.sprite.mapTo(w, QPoint(0, 0))
            cx, cy = sp.x() + w.sprite.width() // 2, sp.y() + w.sprite.height() // 2
            w._dragging = True
            w._press_pos = QPoint(cx, cy)
            w._drag_off = QPoint(cx, cy) - p0
            ev = QMouseEvent(QEvent.MouseMove, QPointF(cx - 120, cy - 90), QPointF(cx - 120, cy - 90),
                             Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            w.mouseMoveEvent(ev)
            def _after():
                p1 = w.pet_col.pos()
                print(f"drag pet before=({p0.x()},{p0.y()}) after=({p1.x()},{p1.y()})", flush=True)
            QTimer.singleShot(800, _after)
            QTimer.singleShot(9000, app.quit)
        QTimer.singleShot(2500, _drag)
    if os.environ.get("PET_DESKTOP_CTXMENU"):
        def _cm():
            w._show_ctx_menu(QPoint(w.width() - 100, w.height() - 120))
            QTimer.singleShot(600, lambda: (w.grab().save(os.environ["PET_DESKTOP_CTXMENU"]), app.quit()))
        QTimer.singleShot(1200, _cm)
    if os.environ.get("PET_DESKTOP_VIEW"):
        w.view = os.environ["PET_DESKTOP_VIEW"]
        w._update_labels()
    shot = os.environ.get("PET_DESKTOP_SCREENSHOT")
    if shot:
        if os.environ.get("PET_DESKTOP_HOVER"):
            QTimer.singleShot(2600, lambda: w.enterEvent(None))
        if os.environ.get("PET_DESKTOP_CHAT"):
            def _chat():
                w.enterEvent(None)
                w.add_message("你好呀，今天过得怎么样？", "user")
                w.add_message("嘿嘿，还不错哦～", "pet")
                w.add_message("就是有点想你了 (｡•́︿•̀｡)", "pet")
                w.last_quick = ["摸摸头", "我也想你", "在忙什么呢"]
                w.on_icon_enter()
            QTimer.singleShot(1500, _chat)
        def _grab():
            w.grab().save(shot)
            app.quit()
        QTimer.singleShot(3500, _grab)
    if os.environ.get("PET_PERF_PROBE"):
        import cProfile, pstats, io
        pr = cProfile.Profile()
        def _start():
            pr.enable()
            def _dump():
                pr.disable()
                s = io.StringIO()
                st_ = pstats.Stats(pr, stream=s).sort_stats("cumulative")
                st_.print_stats(25)
                st_.print_callers("json/__init__.py:304")
                with open(os.environ["PET_PERF_PROBE"], "w", encoding="utf-8") as f:
                    f.write(s.getvalue())
                app.quit()
            QTimer.singleShot(12000, _dump)
        QTimer.singleShot(3000, _start)
    if os.environ.get("PET_ADOPT_FLOW_TEST"):
        # 领养中心全流程功能测试（建议配隔离 PET_HOME；真实 LLM，耗时数分钟）
        def _ck(name, ok):
            print(("PASS " if ok else "FAIL ") + name, flush=True)
            if not ok:
                _ck.failed = True
        _ck.failed = False
        def _flow():
            from PySide6.QtWidgets import QPushButton
            from console_pet import config, state, adoption
            w.open_adopt()
            d = w._adopt_dialog
            _ck("对话框打开", d.isVisible())
            _ck("店员有欢迎语", bool(d.clerk_current))
            # 1) 描述 → 介绍（真实 LLM：基因+名字+物种设定）
            d.input.setText("一只奶黄色的小鸭子，扁扁的嘴巴，圆圆的眼睛")
            d.generate()
            _ck("设计已生成", bool(d.design))
            _ck("像素预览显示", d.preview.isVisible() and not d.preview.pixmap().isNull())
            _ck("物种设定完整", bool(d.design.get("species")) and bool(d.design.get("lore")))
            _ck("领养按钮启用", d.adopt_btn.isEnabled())
            d.grab().save("/tmp/adopt_flow_design.png")
            # 2) 限额耗尽 → 店长进货（不耗LLM）
            lim = adoption.limit_state(); lim["remaining"] = 0; adoption._save_limit(lim)
            old = d.design
            d.regen()
            _ck("限额耗尽拒绝更换", "进货" in d.clerk_current and d.design is old)
            # 3) 恢复1次额度 → 换一个（真实 LLM）
            lim["remaining"] = 1; adoption._save_limit(lim)
            d.regen()
            _ck("换一个成功且扣额度", d.design is not old and adoption.limit_state()["remaining"] == 0)
            # 4) 领养它 → 建档+激活+关窗
            name = d.design["name"]
            d.adopt()
            _ck("领养后对话框关闭", not d.isVisible())
            st = state.load()
            _ck("宠物已建档", bool(st) and st.get("name") == name and st.get("hatched"))
            _ck(" genome有效", bool((st or {}).get("genome", {}).get("base")))
            _ck("激活指针正确", config.ACTIVE_FILE.read_text(encoding="utf-8").strip() == (st or {}).get("pet_id"))
            _ck("出生通知已发", any("来到" in e.get("text", "") for e in
                                 __import__("console_pet.events", fromlist=["read_all"]).read_all(config.notify_file())))
            # 5) ✕ 关闭按钮
            w.open_adopt(); d2 = w._adopt_dialog
            btns = [b for b in d2.findChildren(QPushButton) if b.text() == "✕"]
            _ck("存在关闭按钮", bool(btns))
            if btns:
                btns[0].click()
                _ck("✕点击关闭", not d2.isVisible())
            print("RESULT:", "FAIL" if _ck.failed else "ALL PASS", flush=True)
            app.quit()
        QTimer.singleShot(1500, _flow)
