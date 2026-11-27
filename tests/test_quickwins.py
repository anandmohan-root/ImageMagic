"""Focus distance, colour / gradient backgrounds, transparent PNG of the subject."""
import hashlib
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from bgreplacer import pipeline as P  # noqa: E402
from bgreplacer.pipeline import Edit  # noqa: E402
from tests.test_depth import depth_prep  # noqa: E402


def test_focus_distance_moves_the_sharp_plane():
    p, arr = depth_prep()                      # left half at the subject's depth, right half far
    far = np.asarray(p.render(Edit(depth=100, focus_dist=90))).astype(float)   # depth 0.1
    assert np.abs(far[:, 100:] - arr[:, 100:]).mean() < 1.0            # far half now sharp
    assert far[:, :20].std() < 0.6 * arr[:, :20].astype(float).std()   # near half blurred
    subject = np.asarray(p.render(Edit(depth=100))).astype(float)      # -1 = at the subject
    assert np.abs(subject[:, :60] - arr[:, :60]).mean() < 1.0


def subject_prep():
    arr = np.full((60, 80, 3), (200, 40, 40), np.uint8)
    alpha = np.zeros((60, 80), np.float32)
    alpha[20:40, 30:50] = 1.0
    img = Image.fromarray(arr)
    return P.Prepared(img, alpha, img, fg=img, keep_bg=True)


def test_colour_and_gradient_fill_replace_the_background():
    p = subject_prep()
    out = np.asarray(p.render(Edit(fill="color", fill_colors=((10, 200, 30), (0, 0, 0)))))
    assert tuple(out[2, 2]) == (10, 200, 30) and tuple(out[30, 40]) == (200, 40, 40)
    grad = np.asarray(p.render(Edit(fill="gradient",
                                    fill_colors=((255, 255, 255), (0, 0, 255)))))
    assert tuple(grad[0, 2]) == (255, 255, 255) and tuple(grad[59, 2]) == (0, 0, 255)
    assert 100 < grad[30, 2, 0] < 160                                   # halfway
    assert p.suffix == "_edited" and p.suffix_for(Edit(fill="color")) == "_bg-replaced"
    assert p.suffix_for(Edit()) == "_edited"


def test_cutout_is_transparent_and_follows_edits():
    p = subject_prep()
    png = p.render_cutout(Edit())
    assert png.mode == "RGBA" and png.size == (80, 60)
    a = np.asarray(png)[..., 3]
    assert a[30, 40] == 255 and a[2, 2] == 0
    moved = np.asarray(p.render_cutout(Edit(offset=(0.25, 0.0), out_crop=(0.0, 0.0, 0.5, 1.0))))
    assert moved.shape[:2] == (60, 40) and moved[..., 3].max() == 0    # subject moved out
    bw = np.asarray(p.render_cutout(Edit(look="bw")))
    r, g, b, _ = bw[30, 40]
    assert r == g == b


def test_save_png_never_overwrites(tmp_path):
    main = tmp_path / "photo.jpg"
    Image.new("RGB", (10, 10)).save(main)
    before = hashlib.sha256(main.read_bytes()).hexdigest()
    img = Image.new("RGBA", (10, 10), (1, 2, 3, 0))
    a = P.save_png(img, main, tmp_path)
    b = P.save_png(img, main, tmp_path)
    assert (a.name, b.name) == ("photo_cutout.png", "photo_cutout_1.png")
    with Image.open(a) as im:
        assert im.mode == "RGBA" and im.getpixel((0, 0)) == (1, 2, 3, 0)
    assert hashlib.sha256(main.read_bytes()).hexdigest() == before


def test_window_fill_focus_and_png(jpegs, tiny_model):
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

    slider, label = w.blend_sliders["focus_dist"]
    assert slider.isEnabled() and label.text() == "Person"
    assert slider.value() == round((1 - w.prep.depth_focus) * 100)
    slider.setValue(80)
    assert w.edit.focus_dist == 80 and label.text() == "80"
    w.reset_fx("blur")
    assert w.edit.focus_dist == -1 and w.blend_sliders["focus_dist"][1].text() == "Person"

    assert w.fill_group.buttons()[0].text() == "Photo"
    w.set_fill("gradient")
    assert w.edit.fill == "gradient" and not any(b.isHidden() for b in w.fill_buttons)
    w.set_fill("color")
    assert not w.fill_buttons[0].isHidden() and w.fill_buttons[1].isHidden()

    w.save_png()
    wait_idle(app, w)
    assert w.editing                                       # the editor stays open
    w.save()
    wait_idle(app, w)
    names = sorted(f.name for f in out.iterdir())
    assert names == [f"{main.stem}_bg-replaced.jpg", f"{main.stem}_cutout.png"]
    w.close()


def test_more_options_start_closed_and_open_on_click():
    from PySide6.QtWidgets import QApplication
    from bgreplacer.app import FX, FX_MAIN, MainWindow

    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    assert len(w.more_toggles) == len(FX) + 1                     # Edges, Blur, Style, Collage
    for tab, sliders in FX.items():
        main = [k for k, *_ in sliders[:FX_MAIN[tab]]]
        extra = [k for k, *_ in sliders[FX_MAIN[tab]:]]
        assert all(not w.blend_sliders[k][0].parent().isHidden() for k in main)
        assert all(w.blend_sliders[k][0].parent().isHidden() for k in extra)
    toggle = w.more_toggles[0]
    toggle.click()
    assert not w.blend_sliders["shift"][0].parent().isHidden()
    assert toggle.text().startswith("Fewer")
    toggle.click()
    assert w.blend_sliders["shift"][0].parent().isHidden()
    w.close()
    app.processEvents()


def test_quick_fixes_set_sliders(jpegs, tiny_model):
    from PySide6.QtWidgets import QApplication
    from bgreplacer.app import QUICK_HINT, MainWindow
    from tests.test_ui_smoke import wait_idle

    main, bg, out = jpegs
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.models_dir = tiny_model
    w.main_card.accept_path(str(main))
    w.out_card.accept_path(str(out))
    w.start()
    wait_idle(app, w)
    w.natural_look()
    e = w.edit
    assert (e.feather, e.wrap, e.match) == (20, 25, 35)
    assert w.blend_sliders["feather"][0].value() == 20 and w.quick_hint.text() != QUICK_HINT
    w.portrait_blur()                                  # own background: blur by distance
    assert (w.edit.blur, w.edit.depth, w.edit.focus_dist) == (15, 70, -1)
    assert w.blend_sliders["depth"][0].value() == 70
    w.reset_all()
    assert w.edit == type(w.edit)() and w.quick_hint.text() == QUICK_HINT
    w.discard()

    w.bg_card.accept_path(str(bg))                     # new background: no depth
    w.start()
    wait_idle(app, w)
    w.portrait_blur()
    assert (w.edit.blur, w.edit.depth) == (55, 0)
    w.discard()
    w.close()


def test_auto_tone_is_gentle():
    yy, xx = np.mgrid[0:80, 0:80]
    good = np.dstack([xx * 255 // 79, yy * 255 // 79, np.full_like(xx, 128)]).astype(np.uint8)
    assert P.auto_tone(good) == (0, 0, 0)
    dark = (good * 0.4).astype(np.uint8)
    b, c, s = P.auto_tone(dark)
    assert 10 <= b <= 25                                              # brighter, but gently
    grey = np.full((80, 80, 3), 120, np.uint8)
    grey[:40] = 140                                                   # dull, no colour
    b, c, s = P.auto_tone(grey)
    assert c > 0 and s == 15
    bright = np.full((80, 80, 3), 250, np.uint8)
    assert P.auto_tone(bright)[0] == -20                              # the strongest step down
    alpha = np.zeros((80, 80), np.float32)
    alpha[40:] = 1.0
    half = good.copy()
    half[:40] = 0                                                     # dark outside the person
    assert P.auto_tone(half, alpha) == P.auto_tone(good[40:])        # measured on the person only
