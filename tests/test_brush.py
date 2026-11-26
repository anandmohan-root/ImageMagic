"""Erase / Restore brush: hand fixes to the cut-out."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from bgreplacer import pipeline as P  # noqa: E402
from bgreplacer.pipeline import Edit  # noqa: E402


def prep():
    """Red photo, green square subject in the middle; the cut-out missed its right part."""
    arr = np.full((100, 200, 3), (200, 40, 40), np.uint8)
    arr[30:70, 80:120] = (40, 200, 40)
    alpha = np.zeros((100, 200), np.float32)
    alpha[30:70, 80:100] = 1.0
    img = Image.fromarray(arr)
    fg = Image.fromarray(np.full_like(arr, 7))            # stand-in edge-cleaned colours
    return P.Prepared(img, alpha, Image.new("RGB", (50, 50), (0, 0, 255)), fg=fg), arr


def test_erase_and_restore_are_soft_round_brushes():
    a = np.ones((100, 100), np.float32)
    out, restored = P.apply_strokes(a, (("erase", 0.1, ((0.5, 0.5),)),))
    assert restored is None
    assert out[50, 50] < 0.01 and out[5, 5] == 1.0 and 0.0 < out[50, 61] < 1.0   # soft rim
    out, restored = P.apply_strokes(out, (("restore", 0.05, ((0.5, 0.5),)),))
    assert out[50, 50] > 0.99 and restored[50, 50] > 0.99 and restored[5, 5] == 0.0
    line, _ = P.apply_strokes(np.zeros((100, 100), np.float32),
                              (("restore", 0.03, ((0.1, 0.5), (0.9, 0.5))),))
    assert line[50, 50] > 0.99 and line[20, 50] == 0.0                      # a whole line
    assert np.array_equal(P.apply_strokes(a, ())[0], a)


def test_strokes_fix_the_render_and_restored_parts_use_the_photo():
    p, arr = prep()
    before = np.asarray(p.render(Edit()))
    assert tuple(before[50, 110]) == (0, 0, 255)                           # missed part
    fixed = Edit(strokes=(("restore", 0.06, ((0.55, 0.4), (0.55, 0.6))),
                          ("erase", 0.04, ((0.45, 0.5),))))
    out = np.asarray(p.render(fixed))
    assert tuple(out[50, 110]) == (40, 200, 40)                            # photo colour back
    assert tuple(out[50, 90]) == (0, 0, 255)                               # erased
    assert tuple(out[35, 82]) == (7, 7, 7)                                 # untouched: fg colours
    assert p._strokes[0] == fixed.strokes                                  # cached
    assert np.array_equal(np.asarray(p.render(fixed)), out)


def test_strokes_stay_on_the_photo_through_rotation_and_crop():
    p, _ = prep()
    e = Edit().rotated(1)
    e = Edit(**{**e.__dict__, "src_crop": (0.0, 0.25, 1.0, 1.0)})
    for x, y in ((0.3, 0.7), (0.0, 0.0), (1.0, 1.0)):
        sx, sy = e.source_point(x, y)
        # forward: one clockwise turn maps (u, v) -> (1 - v, u), then the crop
        fx, fy = 1 - sy, sx
        assert abs(fx - x) < 1e-9 and abs((fy - 0.25) / 0.75 - y) < 1e-9
    stroke = (("restore", 0.06, ((0.55, 0.4), (0.55, 0.6))),)
    straight = np.asarray(p.render(Edit(strokes=stroke)))
    turned = np.asarray(p.render(Edit(strokes=stroke).rotated(1)))
    assert np.array_equal(np.rot90(straight, -1), turned)


def test_window_brush_paints_undoes_and_saves(jpegs, tiny_model):
    from PySide6.QtWidgets import QApplication
    from bgreplacer.app import MainWindow
    from tests.test_ui_smoke import wait_idle

    main, _, out = jpegs
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.models_dir = tiny_model
    w.main_card.accept_path(str(main))
    w.out_card.accept_path(str(out))
    w.start()
    wait_idle(app, w)
    w.set_tool("brush")
    assert w.view.mode == "brush" and not w.undo_btn.isEnabled()
    w.on_painted(0.2, 0.2, True)
    w.on_painted(0.202, 0.2, False)                     # too close: skipped
    w.on_painted(0.4, 0.3, False)
    (mode, r, pts), = w.edit.strokes
    assert mode == "erase" and len(pts) == 2 and w.undo_btn.isEnabled()
    w.brush_group.buttons()[1].click()                  # Restore
    w.brush_size.setValue(80)
    w.on_painted(0.5, 0.5, True)
    assert [s[0] for s in w.edit.strokes] == ["erase", "restore"]
    assert w.edit.strokes[1][1] > r                     # bigger brush
    w.undo_stroke()
    assert len(w.edit.strokes) == 1
    w.render_now()
    w.save()
    wait_idle(app, w)
    assert len(list(out.iterdir())) == 1
    w.close()


def test_brush_view_zooms_around_the_mouse_and_moves():
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QPixmap
    from PySide6.QtWidgets import QApplication
    from bgreplacer.app import DARK, Canvas

    app = QApplication.instance() or QApplication([])
    v = Canvas(DARK)
    v.resize(632, 432)                                  # fitted image area: 600 x 400
    pm = QPixmap(300, 200)
    pm.fill(QColor("red"))
    v.set_image(pm, "brush")
    base = v._fit(pm)
    assert (base.width(), base.height()) == (600, 400)
    got = []
    v.painted.connect(lambda x, y, new: got.append((x, y)))

    mouse = QPointF(base.left() + 150, base.top() + 100)  # a quarter in from the top left
    v.zoom_at(mouse, 4)                                 # 1.25 ** 4 = 2.44x
    assert abs(v.zoom - 1.25 ** 4) < 1e-9
    v._paint(mouse, True)
    assert abs(got[-1][0] - 0.25) < 1e-6 and abs(got[-1][1] - 0.25) < 1e-6   # same point
    r = v._fit(pm)
    assert r.width() > 1400 and r.contains(base)        # still covers the whole area

    v.pan_by(QPointF(10_000, 0))                        # can't drag past the edge
    assert abs(v._fit(pm).left() - base.left()) < 1e-6
    v.zoom_at(mouse, 100)
    assert v.zoom == v.MAX_ZOOM
    v.reset_zoom()
    assert v.zoom == 1.0 and v._fit(pm) == base
    v.zoom_at(mouse, 2)
    v.set_image(pm, "move")                             # other tabs never zoom
    assert v.zoom == 1.0 and v._fit(pm) == base
    v.zoom_at(mouse, -3)
    assert v.zoom == 1.0
    app.processEvents()


def test_inpainter_fills_only_the_mask(tiny_model):
    inp = P.Inpainter(P.Inpainter.find(tiny_model))
    img = np.full((300, 400, 3), 200, np.uint8)
    img[100:140, 200:220] = (10, 10, 10)                   # a dark "object"
    mask = np.zeros((300, 400), np.float32)
    mask[95:145, 195:225] = 1.0
    out = inp(img, mask)
    assert out.shape == img.shape and out is not img
    assert abs(int(out[120, 210, 0]) - 128) <= 2           # filled (the stand-in fills grey)
    assert tuple(out[10, 10]) == (200, 200, 200)            # far away: untouched
    assert np.array_equal(out[:90], img[:90])               # outside the soft edge: untouched
    assert np.array_equal(inp(img, np.zeros_like(mask)), img)


def test_remove_strokes_change_the_photo_not_the_cutout(tiny_model):
    p, arr = prep()
    calls = []
    real = P.Inpainter(P.Inpainter.find(tiny_model))
    p.inpainter = lambda img, m: (calls.append(1), real(img, m))[1]
    remove = ("remove", 0.05, ((0.1, 0.5), (0.1, 0.6)))        # red background, left side
    before_alpha = p.photo(Edit())[1]
    main, a = p.photo(Edit(strokes=(remove,)))
    assert np.array_equal(a, before_alpha)                     # outline unchanged
    px = np.asarray(main)[55, 20]
    assert abs(int(px[0]) - 128) <= 3 and abs(int(px[1]) - 128) <= 3   # filled
    assert tuple(np.asarray(main)[5, 190]) == (200, 40, 40)    # rest as photographed
    assert len(calls) == 1
    second = ("remove", 0.05, ((0.9, 0.2),))
    p.photo(Edit(strokes=(remove, second)))
    assert len(calls) == 2                                     # only the new stroke ran
    p.photo(Edit(strokes=(remove,)))                           # undo: cached
    assert len(calls) == 2
    p.inpainter = None                                         # no model: strokes ignored
    p._strokes = ((), None)
    assert np.array_equal(np.asarray(p.photo(Edit(strokes=(("remove", 0.05, ((0.4, 0.4),)),)),
                                             )[0]), arr)


def test_window_remove_object(jpegs, tiny_model):
    from PySide6.QtWidgets import QApplication
    from bgreplacer.app import MainWindow
    from tests.test_ui_smoke import wait_idle

    main, _, out = jpegs
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.models_dir = tiny_model
    w.main_card.accept_path(str(main))
    w.out_card.accept_path(str(out))
    w.start()
    wait_idle(app, w)
    remove = w.brush_group.buttons()[2]
    assert w.prep.inpainter is not None and remove.isEnabled()
    w.set_tool("brush")
    remove.click()
    w.on_painted(0.1, 0.1, True)
    w.on_painted(0.1, 0.3, False)
    assert w.pending and w.edit.strokes == ()                  # shown, not applied yet
    w.on_paint_done()
    wait_idle(app, w)
    (mode, _, pts), = w.edit.strokes
    assert mode == "remove" and len(pts) == 2 and w.pending is None
    w.undo_stroke()
    assert w.edit.strokes == ()
    w.discard()
    w.close()
