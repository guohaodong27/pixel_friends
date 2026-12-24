// 通过 KDE LayerShellQt 把 QWindow 配置为 layer-shell overlay（Wayland 真置顶）。
#include <LayerShellQt/Window>
#include <QWindow>
#include <QMargins>
#include <QSize>
extern "C" {
void pet_setup_layer(void* win, int layer, int anchors, int keyboard, int excl,
                     int mt, int mr, int mb, int ml) {
    QWindow* w = reinterpret_cast<QWindow*>(win);
    if (!w) return;
    LayerShellQt::Window* lw = LayerShellQt::Window::get(w);
    if (!lw) return;
    lw->setLayer(static_cast<LayerShellQt::Window::Layer>(layer));
    lw->setAnchors(static_cast<LayerShellQt::Window::Anchors>(anchors));
    lw->setKeyboardInteractivity(static_cast<LayerShellQt::Window::KeyboardInteractivity>(keyboard));
    lw->setExclusiveZone(excl);
    lw->setMargins(QMargins(ml, mt, mr, mb));
    lw->setActivateOnShow(false);
    lw->setDesiredSize(w->size());
}
}

// 快速路径：拖动时只改边距，不做完整 layer 重配置（避免每帧重设 layer/anchors/size）。
extern "C" {
void pet_set_margins(void* win, int mt, int mr, int mb, int ml) {
    QWindow* w = reinterpret_cast<QWindow*>(win);
    if (!w) return;
    LayerShellQt::Window* lw = LayerShellQt::Window::get(w);
    if (!lw) return;
    lw->setMargins(QMargins(ml, mt, mr, mb));
}
}

// 只改键盘交互模式：0=不抢焦点 1=按需(点击输入框可打字)
extern "C" {
void pet_set_keyboard(void* win, int mode) {
    QWindow* w = reinterpret_cast<QWindow*>(win);
    if (!w) return;
    LayerShellQt::Window* lw = LayerShellQt::Window::get(w);
    if (!lw) return;
    lw->setKeyboardInteractivity(static_cast<LayerShellQt::Window::KeyboardInteractivity>(mode));
}
}
