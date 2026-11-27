"""Passport photos: head placement, size, saving."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

from bgreplacer import passport as PP  # noqa: E402
from bgreplacer.pipeline import models_dir  # noqa: E402


def person():
    """A 'person' 400 x 600: head from row 100 to 260 (chin), shoulders below."""
    img = np.full((600, 400, 3), (90, 140, 60), np.uint8)     # green old background
    alpha = np.zeros((600, 400), np.float32)
    alpha[100:260, 150:250] = 1.0                              # head
    alpha[260:600, 80:320] = 1.0                               # shoulders
    img[alpha > 0.5] = (200, 150, 120)
    return Image.fromarray(img), alpha


def test_sizes_are_300_dots_per_inch():
    assert (PP.px(35), PP.px(45)) == (413, 531)
    assert PP.px(50.8) == 600
    for spec in PP.SPECS.values():
        lo, hi = spec.head_range
        assert lo <= spec.head_mm <= hi and spec.top_mm + hi < spec.h_mm


def test_head_from_face_box_or_guess():
    _, alpha = person()
    head = PP.find_head(alpha, [(150, 140, 100, 118)])          # face box from the brow
    assert head.found and head.cx == 200 and head.crown == 100
    assert abs(head.chin - (140 + 118 * 1.02)) < 1e-6
    guess = PP.find_head(alpha, [])
    assert not guess.found and guess.crown == 100 and abs(guess.cx - 200) < 1
    assert 250 < guess.chin < 360
    empty = PP.find_head(np.zeros((50, 40), np.float32), [])
    assert not empty.found


def test_render_sizes_and_places_the_head():
    img, alpha = person()
    head = PP.Head(200, 100, 260, True)
    spec = PP.SPECS["india"]
    out = np.asarray(PP.render(img, alpha, head, spec))
    assert out.shape == (531, 413, 3)
    assert tuple(out[5, 5]) == (255, 255, 255)                  # white background
    rows = np.nonzero((np.abs(out.astype(int) - (200, 150, 120)).sum(axis=2) < 30).any(axis=1))[0]
    top = rows[0]
    assert abs(top - PP.px(spec.top_mm)) <= 2                   # top of head 4 mm down
    s = PP.px(spec.head_mm) / 160                               # head 160 px -> 31 mm
    chin = top + 160 * s
    assert abs(chin - (PP.px(spec.top_mm) + PP.px(spec.head_mm))) <= 3
    cols = np.nonzero((np.abs(out[top + 5].astype(int) - (200, 150, 120)).sum(axis=1) < 30))[0]
    assert abs((cols[0] + cols[-1]) / 2 - 413 / 2) <= 2         # centred
    moved = np.asarray(PP.render(img, alpha, head, spec, zoom=1.1, shift=(0.1, 0.05)))
    rows2 = np.nonzero((np.abs(moved.astype(int) - (200, 150, 120)).sum(axis=2) < 30).any(axis=1))[0]
    assert rows2[0] > top                                       # moved down
    small = PP.render(img, alpha, head, spec, scale=0.5)
    assert small.size == (round(413 / 2), round(531 / 2)) or abs(small.size[0] - 207) <= 1
    assert PP.guides(spec, (531, 413)) == [PP.px(4), PP.px(4) + PP.px(25), PP.px(4) + PP.px(35)]


@pytest.mark.skipif(PP.FaceFinder.find(models_dir()) is None, reason="face model not downloaded")
def test_face_finder_runs_offline():
    ff = PP.FaceFinder(PP.FaceFinder.find(models_dir()))
    assert ff.faces(np.full((300, 200, 3), 128, np.uint8)) == []    # no face in a grey picture


def test_window_passport_flow(jpegs, tiny_model):
    from PySide6.QtWidgets import QApplication
    from bgreplacer.app import MainWindow
    from tests.test_ui_smoke import wait_idle

    main, _, out = jpegs
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.models_dir = tiny_model                         # no face model here: placed by a guess
    w.main_card.accept_path(str(main))
    w.out_card.accept_path(str(out))
    w.enter_passport()
    wait_idle(app, w)
    assert w.pp is not None and w.pages.currentIndex() == 3 and w.views.currentIndex() == 2
    assert not w.pp[1].found and "No face" in w.pp_note.text()
    w.on_pp_moved(0.02, 0.0)
    w.on_pp_wheel(2)
    assert w.pp_shift == (0.02, 0.0) and w.pp_zoom > 1.0
    w.set_pp_spec("2x2")
    w.save_passport()
    wait_idle(app, w)
    saved = list(out.iterdir())
    assert [f.name for f in saved] == ["photo_passport.jpg"]
    with Image.open(saved[0]) as im:
        assert im.size == (600, 600) and round(im.info["dpi"][0]) == 300
    w.close_passport()
    assert w.pages.currentIndex() == 0 and w.pp is None
    w.close()
