"""PySide6 UI: pick cards (click or drop), one action button, progress,
and a before/after compare view. Follows the Windows light/dark setting."""
from __future__ import annotations

import sys
from dataclasses import replace
from math import hypot
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from PySide6.QtCore import (QByteArray, QEasingCurve, QObject, QPointF, QPropertyAnimation,
                            QRectF, QSize, Qt, QThread, QTimer, QUrl, Property, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QGuiApplication,
                           QIcon, QKeySequence, QShortcut, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QColorDialog, QComboBox,
                               QFileDialog, QFrame,
                               QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit,
                               QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
                               QSlider,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import collage, passport, pipeline

APP_NAME = "ImageMagic"
START_TEXT = "Pick a photo to start. A new background is optional."
JPEG_FILTER = "JPEG images (*.jpg *.jpeg *.JPG *.JPEG)"
JPEG_EXT = {".jpg", ".jpeg"}

# ------------------------------------------------------------------ theme

LIGHT = dict(bg="#F3F4F8", surface="#FFFFFF", surface2="#EEF0F5", border="#E2E5EC",
             text="#12141A", muted="#687082", accent="#5B5BF6", accent2="#9B5CF6",
             accent_soft="#ECECFE", success="#159947", danger="#D93636", canvas="#E9EBF1")
DARK = dict(bg="#0E1015", surface="#171A21", surface2="#1F232C", border="#2A2F3A",
            text="#ECEEF3", muted="#98A1B3", accent="#7476FF", accent2="#A77BFF",
            accent_soft="#262A45", success="#3CCB7F", danger="#FF6B6B", canvas="#12151B")


def is_dark() -> bool:
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:
        return False


def stylesheet(c: dict) -> str:
    return f"""
    QWidget#root {{ background: {c['bg']}; }}
    QWidget {{ color: {c['text']}; font-family: 'Segoe UI Variable Text', 'Segoe UI'; }}
    QLabel#title {{ font-size: 22px; font-weight: 700; }}
    QLabel#badge {{ color: {c['muted']}; font-size: 12px; }}
    QLabel#section {{ color: {c['muted']}; font-size: 11px; font-weight: 600;
                      letter-spacing: 1px; }}
    QLabel#status {{ color: {c['muted']}; font-size: 12px; }}
    QLabel#status[state="ok"] {{ color: {c['success']}; font-weight: 600; }}
    QLabel#status[state="error"] {{ color: {c['danger']}; font-weight: 600; }}
    QFrame#card {{ background: {c['surface']}; border: 1px solid {c['border']};
                   border-radius: 16px; }}
    QFrame#card:hover {{ border-color: {c['accent']}; }}
    QFrame#card:focus {{ border: 2px solid {c['accent']}; }}
    QFrame#card[drop="true"] {{ border: 2px dashed {c['accent']};
                                background: {c['accent_soft']}; }}
    QLabel#cardTitle {{ font-size: 14px; font-weight: 600; background: transparent; }}
    QLabel#cardSub {{ color: {c['muted']}; font-size: 12px; background: transparent; }}
    QPushButton#primary {{
        border: none; border-radius: 14px; min-height: 52px; font-size: 15px;
        font-weight: 600; color: white;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                    stop:0 {c['accent']}, stop:1 {c['accent2']}); }}
    QPushButton#primary:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                    stop:0 {c['accent2']}, stop:1 {c['accent']}); }}
    QPushButton#primary:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
    QPushButton#clear {{ border: none; border-radius: 14px; background: {c['surface2']};
        color: {c['muted']}; font-size: 12px; font-weight: 700; }}
    QPushButton#clear:hover {{ background: {c['danger']}; color: white; }}
    QPushButton#link {{ border: none; background: transparent; color: {c['accent']};
                        font-size: 12px; font-weight: 600; padding: 0; }}
    QPushButton#link:hover {{ text-decoration: underline; }}
    QPushButton#secondary {{ border: 1px solid {c['border']}; border-radius: 14px;
        min-height: 52px; font-size: 15px; font-weight: 600; background: {c['surface']};
        color: {c['danger']}; }}
    QPushButton#secondary:hover {{ border-color: {c['danger']}; }}
    QPushButton#tool {{ border: 1px solid {c['border']}; border-radius: 10px; min-height: 38px;
        padding: 0 12px; font-size: 13px; font-weight: 600; background: {c['surface']}; }}
    QPushButton#tool:hover {{ border-color: {c['accent']}; }}
    QPushButton#tool:pressed {{ background: {c['accent_soft']}; }}
    QFrame#segment {{ background: {c['surface2']}; border-radius: 12px; }}
    QPushButton#seg {{ border: none; border-radius: 9px; min-height: 34px; font-size: 12px;
        padding: 0;
        font-weight: 600; color: {c['muted']}; background: transparent; }}
    QPushButton#seg:checked {{ background: {c['surface']}; color: {c['text']}; }}
    QPushButton#chip {{ border: 1px solid {c['border']}; border-radius: 16px; min-height: 32px;
        font-size: 13px; font-weight: 600; background: {c['surface']}; }}
    QPushButton#chip:hover {{ border-color: {c['accent']}; }}
    QPushButton#chip:checked {{ background: {c['accent']}; border-color: {c['accent']};
        color: white; }}
    QScrollArea {{ background: transparent; border: none; }}
    QWidget#page {{ background: transparent; }}
    QScrollBar:vertical {{ width: 6px; background: transparent; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 3px;
        min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QLabel#hint {{ color: {c['muted']}; font-size: 12px; }}
    QLineEdit {{ border: 1px solid {c['border']}; border-radius: 10px; min-height: 36px;
        padding: 0 10px; font-size: 13px; background: {c['surface']}; }}
    QLineEdit:focus {{ border-color: {c['accent']}; }}
    QComboBox {{ border: 1px solid {c['border']}; border-radius: 10px; min-height: 36px;
        padding: 0 6px; background: {c['surface']}; }}
    QComboBox:hover, QComboBox:focus {{ border-color: {c['accent']}; }}
    QLabel#value {{ color: {c['text']}; font-size: 12px; font-weight: 600; }}
    QSlider:horizontal {{ min-height: 26px; }}
    QSlider::sub-page:horizontal:disabled {{ background: {c['border']}; }}
    QSlider::handle:horizontal:disabled {{ border-color: {c['border']}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['surface2']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: white; border: 2px solid {c['accent']};
        width: 16px; height: 16px; margin: -8px 0; border-radius: 10px; }}
    QProgressBar {{ background: {c['surface2']}; border: none; border-radius: 3px;
                    max-height: 6px; min-height: 6px; }}
    QProgressBar::chunk {{ border-radius: 3px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                    stop:0 {c['accent']}, stop:1 {c['accent2']}); }}
    """


# ------------------------------------------------------------------ icons

ICONS = {
    "photo": '<path d="M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/>'
             '<circle cx="12" cy="11" r="3"/><path d="M7 19c.8-2.6 2.8-4 5-4s4.2 1.4 5 4"/>',
    "landscape": '<path d="M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/>'
                 '<path d="M3 16l5-5 4 4 3-3 6 6"/><circle cx="16" cy="9" r="1.5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "chevron": '<path d="M9 6l6 6-6 6"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>'
               '<path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
    "drop": '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 19h14"/>',
    "rot_left": '<path d="M4 12a8 8 0 1 0 2.6-5.9"/><path d="M4 4v4.5h4.5"/>',
    "rot_right": '<path d="M20 12a8 8 0 1 1-2.6-5.9"/><path d="M20 4v4.5h-4.5"/>',
    "reset": '<path d="M4 12a8 8 0 1 0 2.6-5.9"/><path d="M4 4v4.5h4.5"/>'
             '<circle cx="12" cy="12" r="1.5"/>',
    "target": '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/>'
              '<path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/>'
           '<circle cx="12" cy="12" r="3"/>',
    "grid": '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/>'
            '<rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    "trash": '<path d="M4 7h16"/><path d="M10 11v6M14 11v6"/><path d="M6 7l1 13h10l1-13"/>'
             '<path d="M9 7V4h6v3"/>',
}


def icon(name: str, color: str, size: int, dpr: float = 2.0) -> QPixmap:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round">{ICONS[name]}</svg>')
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def load_preview(path: str, max_side: int) -> QPixmap:
    """Fast, EXIF-upright, downscaled preview (JPEG draft decode)."""
    with open(path, "rb") as f:
        with Image.open(f) as im:
            im.draft("RGB", (max_side, max_side))
            img = ImageOps.exif_transpose(im).convert("RGB")
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    data = img.tobytes("raw", "RGB")
    q = QImage(data, img.width, img.height, 3 * img.width, QImage.Format_RGB888)
    return QPixmap.fromImage(q.copy())


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    img = img.convert("RGB")
    q = QImage(img.tobytes("raw", "RGB"), img.width, img.height, 3 * img.width,
               QImage.Format_RGB888)
    return QPixmap.fromImage(q.copy())


def rounded(pm: QPixmap, size: int, radius: float, dpr: float = 2.0) -> QPixmap:
    """Center-crop pm to a square thumbnail with rounded corners."""
    out = QPixmap(int(size * dpr), int(size * dpr))
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, out.width(), out.height()), radius * dpr, radius * dpr)
    p.setClipPath(path)
    s = pm.scaled(out.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    p.drawPixmap((out.width() - s.width()) // 2, (out.height() - s.height()) // 2, s)
    p.end()
    out.setDevicePixelRatio(dpr)
    return out


# ------------------------------------------------------------------ worker

class Worker(QObject):
    """Runs fn(progress) on a background thread."""
    progress = Signal(int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(self.progress.emit))
        except Exception as e:
            self.failed.emit(str(e))


# ------------------------------------------------------------------ widgets

class PickCard(QFrame):
    """Tappable card: click / Enter / Space opens a picker; also accepts drops."""
    picked = Signal(str)
    THUMB = 52

    def __init__(self, kind: str, icon_name: str, title: str, hint: str, colors: dict,
                 optional: bool = False):
        super().__init__()
        self.kind, self.icon_name, self.hint, self.c = kind, icon_name, hint, colors
        self.path = ""
        self.chosen = False               # True once the user picked or dropped something
        self.setObjectName("card")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)
        self.setFixedHeight(80)

        self.thumb = QLabel()
        self.thumb.setFixedSize(self.THUMB, self.THUMB)
        self.title = QLabel(title, objectName="cardTitle")
        self.sub = QLabel(hint, objectName="cardSub")
        self.sub.setMinimumWidth(10)
        self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        chevron = QLabel()
        chevron.setPixmap(icon("chevron", colors["muted"], 18))
        chevron.setStyleSheet("background: transparent;")

        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addStretch()
        texts.addWidget(self.title)
        texts.addWidget(self.sub)
        texts.addStretch()
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(14)
        row.addWidget(self.thumb)
        row.addLayout(texts, 1)
        self.clear_btn = None
        if optional:
            self.clear_btn = QPushButton("✕", objectName="clear")
            self.clear_btn.setToolTip("Remove: keep the photo's own background")
            self.clear_btn.setCursor(Qt.PointingHandCursor)
            self.clear_btn.setFixedSize(28, 28)
            self.clear_btn.clicked.connect(self.clear)
            self.clear_btn.hide()
            row.addWidget(self.clear_btn)
        row.addWidget(chevron)
        self._tile()

    def _tile(self):
        """Icon tile shown until an image is chosen."""
        s, dpr = self.THUMB, 2.0
        pm = QPixmap(int(s * dpr), int(s * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.c["accent_soft"]))
        p.drawRoundedRect(QRectF(0, 0, s, s), 12, 12)
        p.drawPixmap(QPointF((s - 24) / 2, (s - 24) / 2), icon(self.icon_name, self.c["accent"], 24, dpr))
        p.end()
        self.thumb.setPixmap(pm)

    def set_path(self, path: str, preview: QPixmap | None = None):
        self.path = path
        self.sub.setToolTip(path)
        self._elide()
        if preview is not None:
            self.thumb.setPixmap(rounded(preview, self.THUMB, 12))
        elif not path:
            self._tile()
        if self.clear_btn is not None:
            self.clear_btn.setVisible(bool(path))
        self.picked.emit(path)

    def clear(self):
        self.chosen = False
        self.set_path("")

    def _elide(self):
        text = Path(self.path).name or self.path if self.path else self.hint
        if self.kind == "folder" and self.path:
            text = self.path
        fm = QFontMetrics(self.sub.font())
        self.sub.setText(fm.elidedText(text, Qt.ElideMiddle, max(40, self.sub.width())))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def open_picker(self):
        if self.kind == "folder":
            path = QFileDialog.getExistingDirectory(self, self.title.text(), self.path)
        else:
            path, _ = QFileDialog.getOpenFileName(self, self.title.text(),
                                                  str(Path(self.path).parent) if self.path else "",
                                                  JPEG_FILTER)
        if path:
            self.accept_path(path)

    def accept_path(self, path: str):
        self.chosen = True
        if self.kind == "folder":
            self.set_path(path)
        else:
            try:
                self.set_path(path, load_preview(path, 400))
            except Exception as e:
                QMessageBox.warning(self, "Can't open image", str(e))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.open_picker()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.open_picker()
        else:
            super().keyPressEvent(e)

    # drag & drop
    def _drop_path(self, mime) -> str | None:
        urls = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
        if len(urls) != 1:
            return None
        p = Path(urls[0])
        ok = p.is_dir() if self.kind == "folder" else p.suffix.lower() in JPEG_EXT
        return str(p) if ok else None

    def _set_drop(self, on: bool):
        self.setProperty("drop", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if self._drop_path(e.mimeData()):
            e.acceptProposedAction()
            self._set_drop(True)

    def dragLeaveEvent(self, e):
        self._set_drop(False)

    def dropEvent(self, e):
        self._set_drop(False)
        path = self._drop_path(e.mimeData())
        if path:
            self.accept_path(path)


class Canvas(QWidget):
    """The big preview. Modes:
    view  - photo, or before/after compare with a draggable divider
    move  - edited result; drag moves the subject, wheel resizes it
    crop  - an image with a crop rectangle (drag corners, edges or inside)
    brush - an image you paint on; a circle shows the brush. The wheel zooms
            (around the mouse) and a right-button drag moves the zoomed image
    """
    dropped = Signal(str)
    moved = Signal(float, float)       # drag delta as a fraction of the shown image
    wheeled = Signal(float)            # wheel steps (+ = bigger)
    crop_changed = Signal(tuple)       # (l, t, r, b) fractions of the shown image
    painted = Signal(float, float, bool)   # brush point as fractions; True = new stroke
    paint_done = Signal()                  # the left button was let go in brush mode
    HANDLE = 14

    def __init__(self, colors: dict):
        super().__init__()
        self.c = colors
        self.before: QPixmap | None = None
        self.after: QPixmap | None = None
        self.image: QPixmap | None = None
        self.mode = "view"
        self.crop = QRectF(0, 0, 1, 1)
        self.aspect: float | None = None
        self.peek = False
        self._split = 1.0
        self.busy = False
        self.busy_text = ""
        self._angle = 0
        self._grab = None                # active crop handle
        self._last = QPointF()
        self.brush_r = 10.0              # brush radius in pixels of the shown image
        self._mouse: QPointF | None = None
        self.zoom = 1.0                  # brush mode only: 1 = whole image fits
        self.pan = QPointF()             # zoomed image centre, relative to the fitted centre
        self._panning: QPointF | None = None
        self.spin = QTimer(self, interval=16, timeout=self._tick)
        self.anim = QPropertyAnimation(self, b"split", self)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setMinimumSize(420, 360)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # animatable divider position, 0..1
    def get_split(self):
        return self._split

    def set_split(self, v):
        self._split = max(0.0, min(1.0, v))
        self.update()

    split = Property(float, get_split, set_split)

    # state setters
    def set_before(self, pm: QPixmap | None):
        self.mode = "view"
        self.before, self.after, self._split = pm, None, 1.0
        self.update()

    def set_after(self, pm: QPixmap):
        self.after = pm
        self.anim.stop()
        if self._same_aspect():
            self.anim.setDuration(900)
            self.anim.setStartValue(1.0)
            self.anim.setEndValue(0.5)
            self.anim.setEasingCurve(QEasingCurve.OutCubic)
            self.anim.start()
        self.update()

    def set_image(self, pm: QPixmap, mode: str):
        if mode != "brush":
            self.reset_zoom()
        self.image, self.mode = pm, mode
        self.update()

    MAX_ZOOM = 8.0

    def reset_zoom(self):
        self.zoom, self.pan = 1.0, QPointF()
        self.update()

    def _clamp_pan(self, base: QRectF):
        """Keep the zoomed image covering its normal place: no empty gaps."""
        mx = base.width() * (self.zoom - 1) / 2
        my = base.height() * (self.zoom - 1) / 2
        self.pan = QPointF(min(mx, max(-mx, self.pan.x())), min(my, max(-my, self.pan.y())))

    def zoom_at(self, pos: QPointF, steps: float):
        """Zoom by 1.25 per wheel step, keeping the point under pos still."""
        r1 = self._fit(self.image)
        z = min(self.MAX_ZOOM, max(1.0, self.zoom * 1.25 ** steps))
        if z == self.zoom:
            return
        fx, fy = (pos.x() - r1.left()) / r1.width(), (pos.y() - r1.top()) / r1.height()
        self.zoom = z
        base = self._fit(self.image, zoomed=False)
        w, h = base.width() * z, base.height() * z
        centre = QPointF(pos.x() - fx * w + w / 2, pos.y() - fy * h + h / 2)
        self.pan = centre - base.center()
        self._clamp_pan(base)
        self.update()

    def pan_by(self, d: QPointF):
        self.pan += d
        self._clamp_pan(self._fit(self.image, zoomed=False))
        self.update()

    def set_crop(self, rect: tuple, aspect: float | None):
        l, t, r, b = rect
        self.crop, self.aspect = QRectF(l, t, r - l, b - t), aspect
        self.update()

    def set_busy(self, on: bool, text: str = ""):
        self.busy, self.busy_text = on, text
        self.spin.start() if on else self.spin.stop()
        self.update()

    def _tick(self):
        self._angle = (self._angle + 6) % 360
        self.update()

    def _same_aspect(self) -> bool:
        b, a = self.before, self.after
        return bool(b and a) and abs(b.width() / b.height() - a.width() / a.height()) < 0.01

    def shown(self) -> QPixmap | None:
        if self.mode == "view":
            return self.after if (self.after and not self._same_aspect()) else self.before
        return self.before if self.peek else self.image

    def _fit(self, pm: QPixmap | None, zoomed: bool = True) -> QRectF:
        area = QRectF(self.rect()).adjusted(16, 16, -16, -16)
        if pm is None:
            return area
        w, h = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
        s = min(area.width() / w, area.height() / h)
        if zoomed and self.mode == "brush":
            s *= self.zoom
        r = QRectF(0, 0, w * s, h * s)
        r.moveCenter(area.center() + (self.pan if zoomed and self.mode == "brush" else QPointF()))
        return r

    def _crop_px(self) -> QRectF:
        r, c = self._fit(self.shown()), self.crop
        return QRectF(r.left() + c.left() * r.width(), r.top() + c.top() * r.height(),
                      c.width() * r.width(), c.height() * r.height())

    # painting
    def paintEvent(self, _):
        c = self.c
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        frame = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(c["border"]), 1))
        p.setBrush(QColor(c["canvas"]))
        p.drawRoundedRect(frame, 20, 20)

        pm = self.shown()
        if pm is None:
            self._empty(p)
            return
        r = self._fit(pm)
        clip = QPainterPath()
        clip.addRoundedRect(r.intersected(self._fit(pm, zoomed=False)), 14, 14)
        p.save()
        p.setClipPath(clip)
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        compare = self.mode == "view" and self._same_aspect()
        if compare:
            x = r.left() + r.width() * self._split
            p.setClipRect(QRectF(x, r.top(), r.right() - x, r.height()), Qt.IntersectClip)
            p.drawPixmap(r, self.after, QRectF(self.after.rect()))
        p.restore()

        if compare:
            self._chip(p, "Before", r.topLeft() + QPointF(12, 12), left=True)
            self._chip(p, "After", r.topRight() + QPointF(-12, 12), left=False)
            self._handle(p, r)
        elif self.mode == "view" and self.after is not None:
            self._chip(p, "Saved picture", r.topLeft() + QPointF(12, 12), left=True)
        elif self.peek:
            self._chip(p, "Original", r.topLeft() + QPointF(12, 12), left=True)
        elif self.mode == "crop":
            self._crop_overlay(p, r)
        elif self.mode == "brush" and self.zoom > 1 and not self.busy:
            self._chip(p, f"Zoom {self.zoom * 100:.0f}%",
                       self._fit(pm, zoomed=False).topLeft() + QPointF(12, 12), left=True)
        if self.mode == "brush" and self._mouse is not None and not self.busy:
            k = self.brush_r * r.width() / max(1, pm.width())
            p.setBrush(Qt.NoBrush)
            for color, width in ((QColor(0, 0, 0, 140), 3), (QColor("white"), 1.5)):
                p.setPen(QPen(color, width))
                p.drawEllipse(self._mouse, k, k)
        if self.busy:
            self._busy(p, r)

    def _empty(self, p: QPainter):
        c = self.c
        center = QRectF(self.rect()).center()
        p.drawPixmap(QPointF(center.x() - 20, center.y() - 56), icon("drop", c["muted"], 40))
        f = QFont(self.font())
        f.setPointSizeF(13)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(0, center.y() - 4, self.width(), 24), Qt.AlignCenter,
                   "Drop a photo here")
        f.setPointSizeF(10)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(0, center.y() + 22, self.width(), 20), Qt.AlignCenter,
                   "or choose one on the left. You can edit before saving.")

    def _chip(self, p: QPainter, text: str, anchor: QPointF, left: bool):
        f = QFont(self.font())
        f.setPointSizeF(9)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        w = QFontMetrics(f).horizontalAdvance(text) + 20
        r = QRectF(anchor.x() if left else anchor.x() - w, anchor.y(), w, 24)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 120))
        p.drawRoundedRect(r, 12, 12)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignCenter, text)

    def _handle(self, p: QPainter, r: QRectF):
        x = r.left() + r.width() * self._split
        p.setPen(QPen(QColor(255, 255, 255, 230), 2))
        p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        knob = QRectF(0, 0, 36, 36)
        knob.moveCenter(QPointF(x, r.center().y()))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawEllipse(knob.translated(0, 2))
        p.setBrush(QColor("white"))
        p.drawEllipse(knob)
        p.setPen(QPen(QColor("#4B5563"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        cy = knob.center().y()
        for d in (-1, 1):
            tip = x + d * 9
            p.drawLine(QPointF(tip - d * 4, cy - 5), QPointF(tip, cy))
            p.drawLine(QPointF(tip, cy), QPointF(tip - d * 4, cy + 5))

    def _crop_overlay(self, p: QPainter, r: QRectF):
        cr = self._crop_px()
        shade = QPainterPath()
        shade.addRect(r)
        hole = QPainterPath()
        hole.addRect(cr)
        p.fillPath(shade.subtracted(hole), QColor(0, 0, 0, 140))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        for i in (1, 2):                                  # rule of thirds
            x = cr.left() + cr.width() * i / 3
            y = cr.top() + cr.height() * i / 3
            p.drawLine(QPointF(x, cr.top()), QPointF(x, cr.bottom()))
            p.drawLine(QPointF(cr.left(), y), QPointF(cr.right(), y))
        p.setPen(QPen(QColor("white"), 1.5))
        p.drawRect(cr)
        p.setPen(QPen(QColor("white"), 4, Qt.SolidLine, Qt.SquareCap))
        L = min(18.0, cr.width() / 3, cr.height() / 3)
        for (x, y, dx, dy) in ((cr.left(), cr.top(), 1, 1), (cr.right(), cr.top(), -1, 1),
                               (cr.left(), cr.bottom(), 1, -1), (cr.right(), cr.bottom(), -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + dx * L, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy * L))

    def _busy(self, p: QPainter, r: QRectF):
        clip = QPainterPath()
        clip.addRoundedRect(r, 14, 14)
        p.fillPath(clip, QColor(0, 0, 0, 110))
        f = QFont(self.font())
        f.setPointSizeF(11)
        f.setWeight(QFont.DemiBold)
        card = QRectF(0, 0, max(220, QFontMetrics(f).horizontalAdvance(self.busy_text) + 48), 116)
        card.moveCenter(r.center())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 17, 23, 215))
        p.drawRoundedRect(card, 18, 18)
        ring = QRectF(0, 0, 40, 40)
        ring.moveCenter(QPointF(card.center().x(), card.top() + 38))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 60), 4))
        p.drawEllipse(ring)
        p.setPen(QPen(QColor("white"), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ring, -self._angle * 16, 100 * 16)
        p.setFont(f)
        p.drawText(QRectF(card.left(), ring.bottom() + 12, card.width(), 24), Qt.AlignCenter,
                   self.busy_text)

    # mouse
    def _hit(self, pos: QPointF) -> str | None:
        cr, h = self._crop_px(), self.HANDLE
        near = lambda a, b: abs(a - b) <= h
        inside_y = cr.top() - h <= pos.y() <= cr.bottom() + h
        inside_x = cr.left() - h <= pos.x() <= cr.right() + h
        edge = ""
        if inside_y and near(pos.x(), cr.left()):
            edge += "l"
        elif inside_y and near(pos.x(), cr.right()):
            edge += "r"
        if inside_x and near(pos.y(), cr.top()):
            edge += "t"
        elif inside_x and near(pos.y(), cr.bottom()):
            edge += "b"
        if self.aspect and len(edge) == 1:
            edge = ""                                  # locked ratio: corners only
        if edge:
            return edge
        return "move" if cr.contains(pos) else None

    CURSORS = {"l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor, "t": Qt.SizeVerCursor,
               "b": Qt.SizeVerCursor, "lt": Qt.SizeFDiagCursor, "rb": Qt.SizeFDiagCursor,
               "rt": Qt.SizeBDiagCursor, "lb": Qt.SizeBDiagCursor, "move": Qt.SizeAllCursor}

    def mousePressEvent(self, e):
        if self.mode == "brush" and e.button() == Qt.RightButton and not self.busy:
            self._panning = e.position()               # right-drag moves the zoomed image
            self.setCursor(Qt.ClosedHandCursor)
            return
        if self.busy or e.button() != Qt.LeftButton:
            return
        pos = e.position()
        if self.mode == "view" and self._same_aspect():
            self.anim.stop()
            r = self._fit(self.before)
            self.set_split((pos.x() - r.left()) / max(1.0, r.width()))
        elif self.mode == "move":
            self._last = pos
            self.setCursor(Qt.ClosedHandCursor)
        elif self.mode == "crop":
            self._grab, self._last, self._start = self._hit(pos), pos, self._crop_px()
        elif self.mode == "brush" and not self.peek:
            self._paint(pos, True)

    def _paint(self, pos: QPointF, new: bool):
        r = self._fit(self.image)
        self.painted.emit((pos.x() - r.left()) / r.width(), (pos.y() - r.top()) / r.height(), new)

    def leaveEvent(self, e):
        self._mouse = None
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self.busy:
            return
        if self.mode == "brush":
            self._mouse = pos
            if self._panning is not None and e.buttons() & Qt.RightButton:
                self.pan_by(pos - self._panning)
                self._panning = pos
                return
            self.setCursor(Qt.CrossCursor)
            if e.buttons() & Qt.LeftButton and not self.peek:
                self._paint(pos, False)
            self.update()
            return
        if not e.buttons() & Qt.LeftButton:
            if self.mode == "crop":
                self.setCursor(self.CURSORS.get(self._hit(pos), Qt.ArrowCursor))
            elif self.mode == "move":
                self.setCursor(Qt.OpenHandCursor)
            elif self.mode == "view" and self._same_aspect():
                self.setCursor(Qt.SplitHCursor)
            else:
                self.setCursor(Qt.ArrowCursor)
            return
        if self.mode == "view" and self._same_aspect():
            r = self._fit(self.before)
            self.set_split((pos.x() - r.left()) / max(1.0, r.width()))
        elif self.mode == "move" and not self.peek:
            r = self._fit(self.image)
            d = pos - self._last
            self._last = pos
            self.moved.emit(d.x() / r.width(), d.y() / r.height())
        elif self.mode == "crop" and self._grab and not self.peek:
            self._drag_crop(pos)

    def mouseReleaseEvent(self, e):
        self._grab = self._panning = None
        if self.mode == "move":
            self.setCursor(Qt.OpenHandCursor)
        elif self.mode == "brush":
            self.setCursor(Qt.CrossCursor)
            if e.button() == Qt.LeftButton:
                self.paint_done.emit()

    def wheelEvent(self, e):
        if self.mode == "move" and not self.busy:
            self.wheeled.emit(e.angleDelta().y() / 120)
        elif self.mode == "brush" and not self.busy:
            self.zoom_at(e.position(), e.angleDelta().y() / 120)

    def contextMenuEvent(self, e):
        e.accept()                                   # right button is for moving, no menu

    def _drag_crop(self, pos: QPointF):
        b = self._fit(self.image)
        s, d = self._start, pos - self._last
        x0, y0, x1, y1 = s.left(), s.top(), s.right(), s.bottom()
        g, m = self._grab, 24.0                        # m: minimum size in px
        if g == "move":
            dx = min(max(d.x(), b.left() - x0), b.right() - x1)
            dy = min(max(d.y(), b.top() - y0), b.bottom() - y1)
            x0, x1, y0, y1 = x0 + dx, x1 + dx, y0 + dy, y1 + dy
        else:
            if "l" in g:
                x0 = min(max(x0 + d.x(), b.left()), x1 - m)
            if "r" in g:
                x1 = max(min(x1 + d.x(), b.right()), x0 + m)
            if "t" in g:
                y0 = min(max(y0 + d.y(), b.top()), y1 - m)
            if "b" in g:
                y1 = max(min(y1 + d.y(), b.bottom()), y0 + m)
            if self.aspect and len(g) == 2:            # keep ratio, anchor opposite corner
                w = x1 - x0
                h = w / self.aspect
                room = (y1 - b.top()) if "t" in g else (b.bottom() - y0)
                if h > room:
                    h, w = room, room * self.aspect
                    if "l" in g:
                        x0 = x1 - w
                    else:
                        x1 = x0 + w
                if "t" in g:
                    y0 = y1 - h
                else:
                    y1 = y0 + h
        self.crop_changed.emit(((x0 - b.left()) / b.width(), (y0 - b.top()) / b.height(),
                                (x1 - b.left()) / b.width(), (y1 - b.top()) / b.height()))

    # dropping a main photo onto the canvas (setup screen only)
    def dragEnterEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if (len(urls) == 1 and Path(urls[0]).suffix.lower() in JPEG_EXT
                and not self.busy and self.mode == "view"):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.dropped.emit(e.mimeData().urls()[0].toLocalFile())


class CollageView(Canvas):
    """Collage preview. Grid layouts: drag a photo to move it inside its cell,
    scroll to zoom it, or drag it onto another cell to swap the two.
    Free layout: drag moves a photo, scroll resizes it, Ctrl or Shift + scroll
    rotates it, and pressing it brings it to the front. Accepts dropped JPEGs."""
    panned = Signal(int, float, float)     # cell, dx, dy in picture pixels
    zoomed = Signal(int, float)            # cell, wheel steps (+ = closer / bigger)
    turned = Signal(int, float)            # cell, wheel steps (+ = clockwise)
    raised = Signal(int)                   # cell brought to the front
    swapped = Signal(int, int)
    files_dropped = Signal(list)

    def __init__(self, colors: dict):
        super().__init__(colors)
        self.polys: list = []              # per cell, drawing order: outline in picture pixels
        self.free = False
        self.pic_w = 1
        self._from = self._hover = None

    def show_collage(self, pm: QPixmap | None, polys: list, pic_w: int, free: bool = False):
        self.polys, self.pic_w, self.free = polys, max(1, pic_w), free
        self.set_before(pm)

    def _cell(self, pos: QPointF) -> int | None:
        """Topmost cell under pos."""
        if self.before is None:
            return None
        r = self._fit(self.before)
        k = self.pic_w / r.width()
        pt = QPointF((pos.x() - r.left()) * k, (pos.y() - r.top()) * k)
        return next((i for i in reversed(range(len(self.polys)))
                     if QPolygonF([QPointF(*p) for p in self.polys[i]]).containsPoint(
                         pt, Qt.OddEvenFill)), None)

    def paintEvent(self, e):
        super().paintEvent(e)
        cell = self._hover
        if self.before is None or self.busy or cell is None:
            return
        r = self._fit(self.before)
        k = r.width() / self.pic_w
        poly = QPolygonF([QPointF(r.left() + x * k, r.top() + y * k) for x, y in self.polys[cell]])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        swap = not self.free and self._from is not None and cell != self._from
        p.setPen(QPen(QColor(self.c["accent"] if swap else "white"), 3 if swap else 2))
        p.setBrush(Qt.NoBrush)
        p.drawPolygon(poly)
        if swap:
            self._chip(p, "Drop to swap", poly.boundingRect().topLeft() + QPointF(10, 10),
                       left=True)

    def _empty(self, p: QPainter):
        c = self.c
        center = QRectF(self.rect()).center()
        p.drawPixmap(QPointF(center.x() - 20, center.y() - 56), icon("grid", c["muted"], 40))
        f = QFont(self.font())
        f.setPointSizeF(13)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(0, center.y() - 4, self.width(), 24), Qt.AlignCenter,
                   f"Drop {collage.MIN_PHOTOS} to {collage.MAX_PHOTOS} photos here")
        f.setPointSizeF(10)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(0, center.y() + 22, self.width(), 20), Qt.AlignCenter,
                   "or click Add photos on the left.")

    def mousePressEvent(self, e):
        if self.busy or e.button() != Qt.LeftButton:
            return
        self._from, self._last = self._cell(e.position()), e.position()
        if self._from is not None:
            self.setCursor(Qt.ClosedHandCursor)
            if self.free:
                self.raised.emit(self._from)
                self._from = self._hover = len(self.polys) - 1   # it is drawn last now

    def mouseMoveEvent(self, e):
        pos = e.position()
        cell = None if self.busy else self._cell(pos)
        if self._from is not None and e.buttons() & Qt.LeftButton:
            if self.free or cell == self._from:    # grid: only inside its own cell
                d = pos - self._last
                k = self.pic_w / self._fit(self.before).width()
                self.panned.emit(self._from, d.x() * k, d.y() * k)
            self._last = pos
        else:
            self.setCursor(Qt.OpenHandCursor if cell is not None else Qt.ArrowCursor)
        if cell != self._hover:
            self._hover = cell
            self.update()

    def mouseReleaseEvent(self, e):
        target, start = self._cell(e.position()), self._from
        self._from = None
        if not self.free and start is not None and target is not None and target != start:
            self.swapped.emit(start, target)
        self.setCursor(Qt.OpenHandCursor if target is not None else Qt.ArrowCursor)
        self.update()

    def leaveEvent(self, e):
        self._hover = None
        self.update()

    def wheelEvent(self, e):
        cell = None if self.busy else self._cell(e.position())
        if cell is None:
            return
        steps = e.angleDelta().y() / 120
        if self.free and e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            self.turned.emit(cell, steps)
        else:
            self.zoomed.emit(cell, steps)

    def _jpegs(self, mime) -> list:
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in JPEG_EXT]

    def dragEnterEvent(self, e):
        if self._jpegs(e.mimeData()) and not self.busy:
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.files_dropped.emit(self._jpegs(e.mimeData()))


def layout_icon(layout: str, color: str, dpr: float = 2.0) -> QPixmap:
    """Small drawing of a collage layout, for its chip."""
    w, h = 40, 28
    pm = QPixmap(int(w * dpr), int(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    if layout == collage.FREE:                     # three tilted, overlapping photos
        tint = QColor(color)
        tint.setAlpha(170)                         # overlaps show darker
        p.setBrush(tint)
        for x, y, a in ((12, 11, -12), (27, 10, 9), (20, 18, -3)):
            p.save()
            p.translate(x, y)
            p.rotate(a)
            p.drawRoundedRect(QRectF(-8, -6, 16, 12), 2, 2)
            p.restore()
    else:
        for l, t, r, b in collage.cells(layout):
            p.drawRoundedRect(QRectF(l * w + 1, t * h + 1, (r - l) * w - 2, (b - t) * h - 2), 2, 2)
    p.end()
    return pm


def shape_icon(shape: str, color: str, dpr: float = 2.0) -> QPixmap:
    """Small drawing of a frame shape, for the shape picker."""
    s = 20
    pm = QPixmap(int(s * dpr), int(s * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    box = QRectF(1, 1, s - 2, s - 2)
    pts = collage.shape_points(shape)
    if shape == "circle":
        p.drawEllipse(box)
    elif pts is None:
        p.drawRoundedRect(QRectF(1, 3, s - 2, s - 6), 3, 3)
    else:
        path = QPainterPath(QPointF(1 + pts[0][0] * (s - 2), 1 + pts[0][1] * (s - 2)))
        for x, y in pts[1:]:
            path.lineTo(1 + x * (s - 2), 1 + y * (s - 2))
        path.closeSubpath()
        p.drawPath(path)
    p.end()
    return pm


def swatch(rgb: tuple, border: str, dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(16 * dpr), int(16 * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(border), 1))
    p.setBrush(QColor(*rgb))
    p.drawEllipse(QRectF(1, 1, 14, 14))
    p.end()
    return pm


COLLAGE_PREVIEW = 1200            # long side of the live preview and its photo copies
COLLAGE_SLIDERS = [("spacing", "GAP BETWEEN PHOTOS"), ("margin", "BORDER"),
                   ("corners", "ROUND CORNERS")]
COLLAGE_BGS = [("White", (255, 255, 255)), ("Cream", (245, 239, 226)), ("Grey", (128, 128, 128)),
               ("Black", (0, 0, 0)), ("Navy", (28, 37, 65))]
COLLAGE_SIZES = [("Normal", 3000), ("Large (for print)", 4000)]
TITLE_POSITIONS = [("Top", "top"), ("Bottom", "bottom"), ("Over photos", "over")]
TITLE_COLORS = [("Auto", "auto"), ("Black", "black"), ("White", "white"), ("Gold", "gold")]


# ------------------------------------------------------------------ window

TOOLS = [("adjust", "Adjust"), ("brush", "Brush"), ("colors", "Colours"), ("blend", "Edges"),
         ("blur", "Blur"), ("looks", "Style"), ("crop", "Crop")]
# effect sliders per tab: (Edit field, label, min, max)
# Each tab shows its first FX_MAIN[tab] sliders; the rest sit under "More options".
FX = {
    "blend": [("feather", "SOFT EDGES", 0, 100), ("shadow", "SHADOW", 0, 100),
              ("shift", "OUTLINE SIZE", -100, 100), ("wrap", "EDGE LIGHT", 0, 100),
              ("shadow_dir", "SHADOW SIDE", -100, 100),
              ("shadow_soft", "SHADOW SOFTNESS", 0, 100)],
    "blur": [("blur", "BLUR THE BACKGROUND", 0, 100), ("depth", "BLUR BY DISTANCE", 0, 100),
             ("focus_dist", "WHAT STAYS SHARP", 0, 100),
             ("falloff", "BLUR TOWARDS TOP OR BOTTOM", 0, 100),
             ("focus", "SHARP LINE", 0, 100), ("glow", "GLOW OF BRIGHT LIGHTS", 0, 100)],
    "looks": [("match", "MATCH THE LIGHT", 0, 100), ("vignette", "DARKER CORNERS", 0, 100),
              ("grain", "FILM TEXTURE", 0, 100)],
}
FX_MAIN = {"blend": 2, "blur": 2, "looks": 1}
FX_HINTS = {
    "feather": "Makes the outline of the person softer, so it blends in.",
    "shadow": "Adds a soft shadow of the person on the background behind them.",
    "shift": "Left makes the outline smaller and removes leftover old background. Right "
             "makes it bigger and brings back lost hair.",
    "wrap": "Lets a little light from the background fall on the person's edges.",
    "blur": "Like a camera with a big lens: the background goes soft, the person stays sharp.",
    "depth": "Far things get more blur, like a real camera. Works only when you keep the "
             "photo's own background.",
    "focus_dist": "For Blur by distance. Left keeps near things sharp, right keeps far "
                  "things sharp. It starts at the person.",
    "focus": "For Blur towards top or bottom: 0 = top of the picture, 100 = bottom.",
    "match": "Makes the person's brightness and colour closer to the background's.",
    "grain": "Fine film grain over the whole picture, so it looks like one photo.",
}
FX_CHIPS = {   # tab -> (Edit field, section label, after which slider, options, columns)
    "blur": ("bokeh", "SHAPE OF BLURRED LIGHTS", "focus",
             [("round", "Round"), ("hex", "Hexagon")], 2),
    "looks": ("look", "COLOUR STYLE", "match", [("none", "None"), ("warm", "Warm"), ("cool", "Cool"),
                                        ("golden", "Golden"), ("film", "Film"), ("bw", "B&&W")], 3),
}
SIGNED = {"shift", "shadow_dir"}
QUICK_HINT = "One click sets good values. You can change them after."
ASPECTS = [("Free", None), ("Original", "orig"), ("1:1", 1.0), ("4:5", 0.8),
           ("3:2", 1.5), ("16:9", 16 / 9)]


def section(text: str) -> QLabel:
    return QLabel(text, objectName="section")


def tool_button(text: str, icon_name: str | None, color: str) -> QPushButton:
    b = QPushButton(("  " + text) if icon_name else text, objectName="tool")
    if icon_name:
        b.setIcon(icon(icon_name, color, 18))
        b.setIconSize(QSize(18, 18))
    b.setCursor(Qt.PointingHandCursor)
    return b


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.c = c = DARK if is_dark() else LIGHT
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(stylesheet(c))
        self.setWindowTitle(f"{APP_NAME} (offline)")
        self.setMinimumSize(1040, 720)
        self.setFocusPolicy(Qt.ClickFocus)
        self.segmenter = None             # loaded on first use, then kept
        self.fine_model = None            # matting model for fine hair, loaded on first use
        self.depth_model = None           # loaded on first use
        self.inpainter = None             # object removal model, loaded on first use
        self.face_finder = None           # passport photos: face model, loaded on first use
        self.pp = None                    # passport: (Prepared, Head, toned person) or None
        self.pp_zoom, self.pp_shift = 1.0, (0.0, 0.0)
        self.pp_spec = "india"
        self.pending = None               # (radius, points) of a removal being painted
        self.models_dir = None            # None = the app's own models folder
        self.cache = (None, None)         # (inputs key, Prepared) - skip re-cutting
        self.thread = None
        self.last_output = ""
        self.prep = self.pv = None        # full-size and preview Prepared
        self.edit = pipeline.Edit()
        self.tool = "adjust"
        self.tone_target = "subj"         # which layer the Colors sliders change
        self.crop_target = "out"          # Crop tab: "out" = result, "src" = main photo
        self.brush_mode = "erase"         # Brush tab: "erase" or "restore"
        self.aspect = None
        self.editing = False
        self.render_timer = QTimer(self, singleShot=True, interval=0, timeout=self.render_now)
        self.more_toggles = []            # every "More options" link
        self.photos = []                  # collage: (path, preview copy) per photo
        self.collage = collage.Collage(collage.LAYOUTS[2][0])
        self.collage_px = 3000            # long side of the saved collage
        self.collage_dirty = False        # photos added and not saved since
        self.collage_timer = QTimer(self, singleShot=True, interval=0, timeout=self.show_collage)

        # header
        title = QLabel(APP_NAME, objectName="title")
        lock = QLabel()
        lock.setPixmap(icon("lock", c["muted"], 14))
        badge = QLabel("Private · runs entirely on this PC", objectName="badge")
        badge_row = QHBoxLayout()
        badge_row.setSpacing(6)
        badge_row.addWidget(lock)
        badge_row.addWidget(badge)
        badge_row.addStretch()

        self.pages = QStackedWidget()
        self.pages.addWidget(self._setup_page())
        self.pages.addWidget(self._edit_page())
        self.pages.addWidget(self._collage_page())
        self.pages.addWidget(self._passport_page())

        self.bar = QProgressBar(textVisible=False)
        self.bar.setRange(0, 1000)
        self.bar_anim = QPropertyAnimation(self.bar, b"value", self)
        self.bar_anim.setEasingCurve(QEasingCurve.OutCubic)
        self.status = QLabel(START_TEXT, objectName="status")
        self.status.setWordWrap(True)
        self.reveal = QPushButton("Show in folder", objectName="link")
        self.reveal.setCursor(Qt.PointingHandCursor)
        self.reveal.clicked.connect(self.show_in_folder)
        self.reveal.hide()

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(10)
        left.addWidget(title)
        left.addLayout(badge_row)
        left.addSpacing(10)
        left.addWidget(self.pages, 1)
        left.addWidget(self.bar)
        status_row = QHBoxLayout()
        status_row.addWidget(self.status, 1)
        status_row.addWidget(self.reveal, 0, Qt.AlignTop)
        left.addLayout(status_row)
        left_w = QWidget()
        left_w.setFixedWidth(360)
        left_w.setLayout(left)

        self.view = Canvas(c)
        self.view.dropped.connect(self.main_card.accept_path)
        self.view.moved.connect(self.on_moved)
        self.view.wheeled.connect(self.on_wheel)
        self.view.crop_changed.connect(self.on_crop)
        self.view.painted.connect(self.on_painted)
        self.view.paint_done.connect(self.on_paint_done)
        self.collage_view = CollageView(c)
        self.collage_view.files_dropped.connect(self.add_photos)
        self.collage_view.panned.connect(self.on_cell_pan)
        self.collage_view.zoomed.connect(self.on_cell_zoom)
        self.collage_view.turned.connect(self.on_cell_turn)
        self.collage_view.raised.connect(self.on_cell_raise)
        self.collage_view.swapped.connect(self.on_cell_swap)
        self.views = QStackedWidget()
        self.views.addWidget(self.view)
        self.views.addWidget(self.collage_view)
        self.pp_view = Canvas(c)
        self.pp_view.moved.connect(self.on_pp_moved)
        self.pp_view.wheeled.connect(self.on_pp_wheel)
        self.views.addWidget(self.pp_view)

        root = QHBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(28)
        root.addWidget(left_w)
        root.addWidget(self.views, 1)
        self.refresh()

    # ---------------------------------------------------------- page builders
    def _setup_page(self) -> QWidget:
        c = self.c
        self.main_card = PickCard("file", "photo", "Main photo", "Choose or drop a JPEG photo", c)
        self.bg_card = PickCard("file", "landscape", "New background",
                                "Optional · leave empty to keep the original", c, optional=True)
        self.out_card = PickCard("folder", "folder", "Save to", "Choose a folder", c)
        self.main_card.picked.connect(self.on_main)
        for card in (self.bg_card, self.out_card):
            card.picked.connect(self.on_other)
        for card in (self.main_card, self.bg_card, self.out_card):
            shadow = QGraphicsDropShadowEffect(card, blurRadius=24, xOffset=0, yOffset=4)
            shadow.setColor(QColor(0, 0, 0, 60 if is_dark() else 18))
            card.setGraphicsEffect(shadow)
        self.run_btn = QPushButton("  Replace background", objectName="primary")
        self.run_btn.setIcon(icon("sparkle", "#FFFFFF", 20))
        self.run_btn.setIconSize(QSize(20, 20))
        self.run_btn.setCursor(Qt.PointingHandCursor)
        self.run_btn.clicked.connect(self.start)

        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        for label, card in (("PHOTO", self.main_card), ("BACKGROUND", self.bg_card),
                            ("OUTPUT", self.out_card)):
            lay.addWidget(section(label))
            lay.addWidget(card)
            lay.addSpacing(4)
        lay.addStretch()
        self.collage_btn = tool_button("Make a collage", "grid", self.c["accent"])
        self.collage_btn.setToolTip("Put 2 to 9 photos together in one picture.")
        self.collage_btn.clicked.connect(self.enter_collage)
        lay.addWidget(self.collage_btn)
        self.passport_btn = tool_button("Passport photo", "photo", self.c["accent"])
        self.passport_btn.setToolTip("Make a passport or ID photo from the main photo.")
        self.passport_btn.clicked.connect(self.enter_passport)
        lay.addWidget(self.passport_btn)
        self.next_btn = tool_button("Start new", "reset", self.c["accent"])
        self.next_btn.setToolTip("Clear the photo, background and settings and start again. "
                                 "The output folder stays.")
        self.next_btn.clicked.connect(self.start_new)
        self.next_btn.hide()                       # shown after Save or Discard
        lay.addWidget(self.next_btn)
        lay.addWidget(self.run_btn)
        return page

    def _edit_page(self) -> QWidget:
        c, a = self.c, self.c["accent"]
        # segmented tool switch
        seg = QFrame(objectName="segment")
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(4, 4, 4, 4)
        seg_lay.setSpacing(2)
        self.tool_group = QButtonGroup(self)
        for key, text in TOOLS:
            b = QPushButton(text, objectName="seg", checkable=True)
            b.setCursor(Qt.PointingHandCursor)
            b.setProperty("tool", key)
            self.tool_group.addButton(b)
            seg_lay.addWidget(b)
            if key == "adjust":
                b.setChecked(True)
        self.tool_group.buttonClicked.connect(lambda b: self.set_tool(b.property("tool")))

        # adjust options
        adjust = QWidget(objectName="page")
        al = QVBoxLayout(adjust)
        al.setContentsMargins(0, 0, 8, 0)
        al.setSpacing(8)
        al.addWidget(section("QUICK FIXES"))
        quick = QHBoxLayout()
        natural = tool_button("Natural look", "sparkle", a)
        natural.setToolTip("Soft edges, a little edge light and matched light, so the person "
                           "looks like they belong in the picture.")
        natural.clicked.connect(self.natural_look)
        portrait = tool_button("Portrait blur", "eye", a)
        portrait.setToolTip("Blurs the background like a camera with a big lens.")
        portrait.clicked.connect(self.portrait_blur)
        quick.addWidget(natural)
        quick.addWidget(portrait)
        al.addLayout(quick)
        self.quick_hint = QLabel(QUICK_HINT, objectName="hint", wordWrap=True)
        al.addWidget(self.quick_hint)
        al.addSpacing(6)
        al.addWidget(section("TURN THE WHOLE PHOTO"))
        rot = QHBoxLayout()
        rl, rr = tool_button("Left", "rot_left", a), tool_button("Right", "rot_right", a)
        rl.clicked.connect(lambda: self.rotate(-1))
        rr.clicked.connect(lambda: self.rotate(1))
        rot.addWidget(rl)
        rot.addWidget(rr)
        al.addLayout(rot)
        al.addSpacing(6)
        self.tilt, self.tilt_val = self._slider(al, "TILT THE PERSON", -450, 450, 0, self.on_tilt)
        self.size, self.size_val = self._slider(al, "PERSON SIZE", 10, 400, 100, self.on_size)
        al.addSpacing(6)
        al.addWidget(section("POSITION"))
        al.addWidget(QLabel("Drag the person on the preview to move them. Scroll to make them bigger or smaller.",
                            objectName="hint", wordWrap=True))
        pos = QHBoxLayout()
        center, reset = tool_button("Center", "target", a), tool_button("Reset all", "reset", a)
        center.clicked.connect(self.center_subject)
        reset.clicked.connect(self.reset_all)
        pos.addWidget(center)
        pos.addWidget(reset)
        al.addLayout(pos)
        al.addStretch()

        # crop photo options
        src = QWidget()
        sl = QVBoxLayout(src)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(8)
        sl.addWidget(section("TRIM THE ORIGINAL PHOTO"))
        sl.addWidget(QLabel("Trim the original photo, for example to remove an object at the "
                            "edge. Drag the corners or edges on the preview. The final picture "
                            "follows this trim.", objectName="hint", wordWrap=True))
        b = tool_button("Undo the trim", "reset", a)
        b.clicked.connect(lambda: self.set_edit(src_crop=(0.0, 0.0, 1.0, 1.0)))
        sl.addWidget(b)
        sl.addStretch()

        # crop result options
        out = QWidget()
        ol = QVBoxLayout(out)
        ol.setContentsMargins(0, 0, 0, 0)
        ol.setSpacing(8)
        ol.addWidget(section("PICTURE SHAPE"))
        grid = QGridLayout()
        grid.setSpacing(8)
        self.aspect_group = QButtonGroup(self)
        for i, (name, value) in enumerate(ASPECTS):
            chip = QPushButton(name, objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("aspect", name)
            self.aspect_group.addButton(chip)
            grid.addWidget(chip, i // 3, i % 3)
            if value is None:
                chip.setChecked(True)
        self.aspect_group.buttonClicked.connect(lambda b: self.set_aspect(b.property("aspect")))
        ol.addLayout(grid)
        ol.addWidget(QLabel("Drag the corners or the frame on the preview.",
                            objectName="hint", wordWrap=True))
        b = tool_button("Undo the crop", "reset", a)
        b.clicked.connect(self.reset_out_crop)
        ol.addWidget(b)
        ol.addStretch()

        # colors options
        colors = QWidget(objectName="page")
        cl = QVBoxLayout(colors)
        cl.setContentsMargins(0, 0, 8, 0)
        cl.setSpacing(8)
        cl.addWidget(section("BACKGROUND"))
        fills = QHBoxLayout()
        fills.setSpacing(8)
        self.fill_group = QButtonGroup(self)
        for key, text in (("none", "Photo"), ("color", "Colour"), ("gradient", "Colour fade")):
            chip = QPushButton(text, objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("fill", key)
            chip.setChecked(key == "none")
            self.fill_group.addButton(chip)
            fills.addWidget(chip)
        self.fill_group.buttonClicked.connect(lambda b: self.set_fill(b.property("fill")))
        cl.addLayout(fills)
        picks = QHBoxLayout()
        picks.setSpacing(8)
        self.fill_buttons = []
        for i in range(2):
            b = tool_button("Colour", None, a)
            b.clicked.connect(lambda _=False, i=i: self.pick_fill_color(i))
            picks.addWidget(b)
            self.fill_buttons.append(b)
        cl.addLayout(picks)
        cl.addSpacing(6)
        cl.addWidget(section("CHANGE THE COLOURS OF"))
        targets = QHBoxLayout()
        targets.setSpacing(8)
        self.tone_group = QButtonGroup(self)
        for key, text in (("subj", "Person"), ("bg", "Background")):
            chip = QPushButton(text, objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("target", key)
            chip.setChecked(key == "subj")
            self.tone_group.addButton(chip)
            targets.addWidget(chip)
        self.tone_group.buttonClicked.connect(lambda b: self.set_tone_target(b.property("target")))
        cl.addLayout(targets)
        cl.addSpacing(6)
        self.tone_sliders = [
            self._slider(cl, label, -100, 100, 0, lambda v, i=i: self.on_tone(i, v))
            for i, label in enumerate(("BRIGHTNESS", "CONTRAST", "SATURATION"))]
        cl.addSpacing(6)
        b = tool_button("Reset colours", "reset", a)
        b.clicked.connect(self.reset_tone)
        cl.addWidget(b)
        cl.addStretch()

        # effect pages (Edges, Blur, Style) are generated from FX / FX_CHIPS / FX_MAIN
        self.blend_sliders = {}           # every effect slider, by Edit field
        self.chip_groups = {}             # Edit field -> QButtonGroup
        defaults = pipeline.Edit()
        fx_pages = []
        for tab, sliders in FX.items():
            page = QWidget(objectName="page")
            pl = QVBoxLayout(page)
            pl.setContentsMargins(0, 0, 8, 0)
            pl.setSpacing(8)
            lay = pl
            for i, (key, label, lo, hi) in enumerate(sliders):
                if i == FX_MAIN[tab]:
                    lay = self._more(pl)
                self.blend_sliders[key] = self._slider(
                    lay, label, lo, hi, getattr(defaults, key),
                    lambda v, k=key: self.set_edit(**{k: v}))
                if key in FX_HINTS:
                    lay.addWidget(QLabel(FX_HINTS[key], objectName="hint", wordWrap=True))
                chips = FX_CHIPS.get(tab)
                if chips and chips[2] == key:
                    field, title, _, options, cols = chips
                    lay.addWidget(section(title))
                    grid = QGridLayout()
                    grid.setSpacing(8)
                    group = self.chip_groups[field] = QButtonGroup(self)
                    for i, (value, text) in enumerate(options):
                        chip = QPushButton(text, objectName="chip", checkable=True)
                        chip.setCursor(Qt.PointingHandCursor)
                        chip.setProperty("value", value)
                        chip.setChecked(value == getattr(defaults, field))
                        group.addButton(chip)
                        grid.addWidget(chip, i // cols, i % cols)
                    group.buttonClicked.connect(
                        lambda btn, f=field: self.set_edit(**{f: btn.property("value")}))
                    lay.addLayout(grid)
            pl.addSpacing(6)
            b = tool_button(f"Reset {dict(TOOLS)[tab].lower()}", "reset", a)
            b.clicked.connect(lambda _=False, t=tab: self.reset_fx(t))
            pl.addWidget(b)
            pl.addStretch()
            area = QScrollArea()
            area.setWidget(page)
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.NoFrame)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            fx_pages.append(area)

        # crop: result or main photo
        crop = QWidget()
        kl = QVBoxLayout(crop)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.setSpacing(8)
        kl.addWidget(section("WHAT TO CROP"))
        which = QHBoxLayout()
        which.setSpacing(8)
        self.crop_group = QButtonGroup(self)
        for key, text in (("out", "Final picture"), ("src", "Original photo")):
            chip = QPushButton(text, objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("target", key)
            chip.setChecked(key == "out")
            self.crop_group.addButton(chip)
            which.addWidget(chip)
        self.crop_group.buttonClicked.connect(lambda b: self.set_tool(b.property("target")))
        kl.addLayout(which)
        kl.addSpacing(6)
        self.crop_pages = QStackedWidget()
        self.crop_pages.addWidget(out)
        self.crop_pages.addWidget(src)
        kl.addWidget(self.crop_pages, 1)

        # brush: hand fixes to the cut-out
        brush = QWidget(objectName="page")
        bl = QVBoxLayout(brush)
        bl.setContentsMargins(0, 0, 8, 0)
        bl.setSpacing(8)
        bl.addWidget(section("WHAT THE BRUSH DOES"))
        modes = QVBoxLayout()
        modes.setSpacing(8)
        self.brush_group = QButtonGroup(self)
        for key, text in (("erase", "Erase from person"), ("restore", "Restore to person"),
                          ("remove", "Remove object")):
            chip = QPushButton(text, objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("mode", key)
            chip.setChecked(key == "erase")
            self.brush_group.addButton(chip)
            modes.addWidget(chip)
        self.brush_group.buttonClicked.connect(
            lambda b: setattr(self, "brush_mode", b.property("mode")))
        bl.addLayout(modes)
        bl.addSpacing(6)
        self.brush_size, self.brush_size_val = self._slider(bl, "BRUSH SIZE", 1, 100, 30,
                                                            self.on_brush_size)
        bl.addWidget(QLabel("Red parts are not part of the person. Erase from person takes "
                            "a part away; Restore to person brings a part back.",
                            objectName="hint", wordWrap=True))
        bl.addWidget(QLabel("Remove object: paint over something you don't want, such as a "
                            "bin or a stranger. When you let go, it is filled in with matching "
                            "scenery. Ctrl+Z undoes the last stroke.",
                            objectName="hint", wordWrap=True))
        bl.addWidget(QLabel("To fix small parts like hair, scroll on the photo to zoom in, and "
                            "drag with the right mouse button to move around.",
                            objectName="hint", wordWrap=True))
        fix = QHBoxLayout()
        self.undo_btn = tool_button("Undo", "rot_left", a)
        self.undo_btn.clicked.connect(self.undo_stroke)
        self.clear_strokes_btn = tool_button("Clear all", "reset", a)
        self.clear_strokes_btn.clicked.connect(lambda: self.set_edit(strokes=()))
        fix.addWidget(self.undo_btn)
        fix.addWidget(self.clear_strokes_btn)
        bl.addLayout(fix)
        whole = tool_button("Show whole photo", "target", a)
        whole.clicked.connect(lambda: self.view.reset_zoom())   # view is built later
        bl.addWidget(whole)
        bl.addStretch()
        QShortcut(QKeySequence.Undo, self, activated=self.undo_stroke)

        self.tool_pages = QStackedWidget()
        def scrolled(page: QWidget) -> QScrollArea:    # taller than the panel on small windows
            area = QScrollArea()
            area.setWidget(page)
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.NoFrame)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            return area

        for w in (scrolled(adjust), scrolled(brush), scrolled(colors), *fx_pages, crop):
            self.tool_pages.addWidget(w)

        self.compare_btn = tool_button("Hold to see the original photo", "eye", a)
        self.compare_btn.pressed.connect(lambda: self.peek(True))
        self.compare_btn.released.connect(lambda: self.peek(False))
        self.png_btn = tool_button("Save the person only (no background)", "drop", a)
        self.png_btn.setToolTip("Saves a PNG picture of the person with your changes, with a see-through background.")
        self.png_btn.clicked.connect(self.save_png)

        self.discard_btn = QPushButton("  Discard", objectName="secondary")
        self.discard_btn.setIcon(icon("trash", c["danger"], 18))
        self.discard_btn.setIconSize(QSize(18, 18))
        self.discard_btn.setCursor(Qt.PointingHandCursor)
        self.discard_btn.clicked.connect(self.discard)
        self.save_btn = QPushButton("  Save", objectName="primary")
        self.save_btn.setIcon(icon("drop", "#FFFFFF", 20))
        self.save_btn.setIconSize(QSize(20, 20))
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self.save)
        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addWidget(self.discard_btn, 1)
        actions.addWidget(self.save_btn, 1)

        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(seg)
        lay.addWidget(self.tool_pages, 1)
        lay.addWidget(self.compare_btn)
        lay.addWidget(self.png_btn)
        lay.addLayout(actions)
        self.edit_page = page
        return page

    def _more(self, lay) -> QVBoxLayout:
        """A "More options" link that opens a hidden group; returns its layout."""
        box = QWidget(objectName="page")
        inner = QVBoxLayout(box)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(8)
        box.hide()
        toggle = QPushButton("More options  ▾", objectName="link", checkable=True)
        toggle.setCursor(Qt.PointingHandCursor)
        toggle.toggled.connect(lambda on: (box.setVisible(on), toggle.setText(
            "Fewer options  ▴" if on else "More options  ▾")))
        lay.addWidget(toggle, 0, Qt.AlignLeft)
        lay.addWidget(box)
        self.more_toggles.append(toggle)
        return inner

    def _chips(self, lay, options, cols, slot, checked) -> QButtonGroup:
        """Grid of checkable chips; options are (text, value, icon or None)."""
        grid = QGridLayout()
        grid.setSpacing(8)
        group = QButtonGroup(self)
        for i, (text, value, ic) in enumerate(options):
            chip = QPushButton(text, objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("value", value)
            chip.setChecked(value == checked)
            if ic is not None:
                chip.setIcon(ic)
            group.addButton(chip)
            grid.addWidget(chip, i // cols, i % cols)
        group.buttonClicked.connect(lambda b: slot(b.property("value")))
        lay.addLayout(grid)
        return group

    def _collage_page(self) -> QWidget:
        c, a = self.c, self.c["accent"]
        d = self.collage
        page = QWidget(objectName="page")
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 8, 0)
        pl.setSpacing(8)
        pl.addWidget(section("PHOTOS"))
        self.photo_count = QLabel(objectName="hint", wordWrap=True)
        pl.addWidget(self.photo_count)
        row = QHBoxLayout()
        add, clear = tool_button("Add photos", "photo", a), tool_button("Clear", "trash", c["danger"])
        add.clicked.connect(self.pick_photos)
        clear.clicked.connect(self.clear_photos)
        row.addWidget(add)
        row.addWidget(clear)
        pl.addLayout(row)
        pl.addWidget(QLabel("On the preview: drag a photo to choose which part shows, scroll "
                            "to zoom in, or drag it onto another photo to swap them.",
                            objectName="hint", wordWrap=True))
        pl.addSpacing(6)
        pl.addWidget(section("LAYOUT"))
        self.layout_grid = QGridLayout()
        self.layout_grid.setSpacing(8)
        self.layout_group = QButtonGroup(self)
        self.layout_group.buttonClicked.connect(
            lambda b: self.set_collage(layout=b.property("value"), views=[]))
        pl.addLayout(self.layout_grid)
        self.free_hint = QLabel("Free: drag a photo to move it, scroll to make it bigger or "
                                "smaller, hold Ctrl and scroll to turn it. Click a photo to "
                                "bring it to the front.",
                                objectName="hint", wordWrap=True)
        self.free_reset = tool_button("Reset positions", "reset", a)
        self.free_reset.clicked.connect(
            lambda: self.set_collage(free=[], order=list(range(len(self.photos)))))
        pl.addWidget(self.free_hint)
        pl.addWidget(self.free_reset)
        pl.addSpacing(6)
        pl.addWidget(section("PICTURE SHAPE"))
        shapes = [(n, v, None) for n, v in ASPECTS if isinstance(v, float)]
        self.shape_group = self._chips(pl, shapes, 4, lambda v: self.set_collage(aspect=v), d.aspect)
        pl.addSpacing(6)
        self.collage_sliders = {
            key: self._slider(pl, label, 0, 100, getattr(d, key),
                              lambda v, k=key: self.set_collage(**{k: v}))
            for key, label in COLLAGE_SLIDERS}
        pl.addSpacing(6)
        pl.addWidget(section("BACKGROUND"))
        bgs = [(n, n, QIcon(swatch(rgb, c["border"]))) for n, rgb in COLLAGE_BGS]
        self.bg_group = self._chips(pl, bgs + [("Custom…", "custom", None)], 3,
                                    self.set_collage_bg, "White")
        pl.addSpacing(6)
        pl.addWidget(section("TITLE"))
        self.title_edit = QLineEdit(placeholderText="Add a title (optional)", maxLength=80)
        self.title_edit.textChanged.connect(lambda t: self.set_collage(title=t))
        pl.addWidget(self.title_edit)
        self.title_pos_group = self._chips(pl, [(t, v, None) for t, v in TITLE_POSITIONS], 3,
                                           lambda v: self.set_collage(title_pos=v), d.title_pos)
        pl.addSpacing(6)
        pl.addWidget(section("EACH PHOTO"))
        pl.addWidget(QLabel("Choose a frame shape and type a caption (optional) for each photo. "
                            "In a circle, heart, hexagon or star, the caption goes under it.",
                            objectName="hint", wordWrap=True))
        self.caption_host = QWidget(objectName="page")
        QVBoxLayout(self.caption_host).setContentsMargins(0, 0, 0, 0)
        self.caption_host.layout().setSpacing(6)
        pl.addWidget(self.caption_host)
        pl.addSpacing(6)
        more = self._more(pl)
        more.addWidget(section("TITLE COLOUR"))
        colors = [(t, v, QIcon(swatch(collage.TEXT_COLORS[v], c["border"]))
                   if collage.TEXT_COLORS[v] else None) for t, v in TITLE_COLORS]
        self.title_color_group = self._chips(more, colors, 4,
                                             lambda v: self.set_collage(text_color=v), d.text_color)
        more.addSpacing(6)
        more.addWidget(section("LETTER STYLE"))
        self.font_group = self._chips(more, [(n, n, None) for n in collage.FONTS], 2,
                                      lambda v: self.set_collage(font=v), d.font)
        for chip in self.font_group.buttons():         # each chip shows its own font
            f = QFont(chip.property("value"))
            f.setPointSizeF(10)
            chip.setFont(f)
        self.collage_sliders["text_size"] = self._slider(
            more, "TEXT SIZE", 0, 100, d.text_size, lambda v: self.set_collage(text_size=v))
        more.addSpacing(6)
        more.addWidget(section("COLOUR STYLE"))
        looks = [(t, v, None) for v, t in FX_CHIPS["looks"][3]]
        self.collage_look = self._chips(more, looks, 3, lambda v: self.set_collage(look=v), d.look)
        for key, label in (("vignette", "DARKER CORNERS"), ("grain", "FILM TEXTURE")):
            self.collage_sliders[key] = self._slider(
                more, label, 0, 100, getattr(d, key), lambda v, k=key: self.set_collage(**{k: v}))
        more.addSpacing(6)
        more.addWidget(section("PICTURE SIZE"))
        self.size_group = self._chips(more, [(t, v, None) for t, v in COLLAGE_SIZES], 2,
                                      self.set_collage_px, self.collage_px)
        pl.addSpacing(6)
        self.collage_out = QLabel(objectName="hint", wordWrap=True)
        pl.addWidget(self.collage_out)
        change = QPushButton("Change folder", objectName="link")
        change.setCursor(Qt.PointingHandCursor)
        change.clicked.connect(self.out_card.open_picker)
        pl.addWidget(change, 0, Qt.AlignLeft)
        pl.addStretch()
        area = QScrollArea()
        area.setWidget(page)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.collage_close = QPushButton("  Discard", objectName="secondary")
        self.collage_close.setIcon(icon("trash", c["danger"], 18))
        self.collage_close.setIconSize(QSize(18, 18))
        self.collage_close.setCursor(Qt.PointingHandCursor)
        self.collage_close.clicked.connect(self.close_collage)
        self.collage_save = QPushButton("  Save", objectName="primary")
        self.collage_save.setIcon(icon("drop", "#FFFFFF", 20))
        self.collage_save.setIconSize(QSize(20, 20))
        self.collage_save.setCursor(Qt.PointingHandCursor)
        self.collage_save.clicked.connect(self.save_collage)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 14, 0)  # line up with the list: its 8 px margin + 6 px scroll bar
        actions.setSpacing(10)
        actions.addWidget(self.collage_close, 1)
        actions.addWidget(self.collage_save, 1)
        outer = QWidget()
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(18)
        lay.addWidget(area, 1)
        lay.addLayout(actions)
        self.collage_page = area
        return outer

    def _passport_page(self) -> QWidget:
        c, a = self.c, self.c["accent"]
        page = QWidget(objectName="page")
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 8, 0)
        pl.setSpacing(8)
        pl.addWidget(section("PASSPORT PHOTO"))
        self.pp_note = QLabel(objectName="hint", wordWrap=True)
        pl.addWidget(self.pp_note)
        pl.addSpacing(6)
        pl.addWidget(section("PHOTO SIZE"))
        self.pp_size_group = self._chips(
            pl, [(spec.label, key, None) for key, spec in passport.SPECS.items()], 1,
            self.set_pp_spec, self.pp_spec)
        pl.addSpacing(6)
        self.pp_head, self.pp_head_val = self._slider(pl, "HEAD SIZE", 80, 120, 100,
                                                      self.on_pp_head)
        pl.addWidget(QLabel("Drag the person on the photo to move them; scroll to make the "
                            "head bigger or smaller. The top of the head goes on the top "
                            "line, and the chin between the two lower lines.",
                            objectName="hint", wordWrap=True))
        again = tool_button("Place it again", "target", a)
        again.clicked.connect(self.reset_pp)
        pl.addWidget(again)
        pl.addWidget(QLabel("Check the rules of the office you apply to before printing. "
                            "The photo is saved at 300 dots per inch, so it prints at the "
                            "right size.", objectName="hint", wordWrap=True))
        pl.addStretch()
        area = QScrollArea()
        area.setWidget(page)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        close = QPushButton("  Close", objectName="secondary")
        close.setIcon(icon("trash", c["danger"], 18))
        close.setIconSize(QSize(18, 18))
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close_passport)
        self.pp_save = QPushButton("  Save", objectName="primary")
        self.pp_save.setIcon(icon("drop", "#FFFFFF", 20))
        self.pp_save.setIconSize(QSize(20, 20))
        self.pp_save.setCursor(Qt.PointingHandCursor)
        self.pp_save.clicked.connect(self.save_passport)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 14, 0)
        actions.setSpacing(10)
        actions.addWidget(close, 1)
        actions.addWidget(self.pp_save, 1)
        outer = QWidget()
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(18)
        lay.addWidget(area, 1)
        lay.addLayout(actions)
        self.pp_page = area
        return outer

    def _slider(self, lay, label, lo, hi, val, slot):
        head = QHBoxLayout()
        head.addWidget(section(label))
        value = QLabel(objectName="value")
        head.addStretch()
        head.addWidget(value)
        lay.addLayout(head)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        s.setCursor(Qt.PointingHandCursor)
        s.valueChanged.connect(slot)
        lay.addWidget(s)
        return s, value

    # ---------------------------------------------------------- setup state
    def ready(self) -> bool:
        return bool(self.main_card.path and self.out_card.path)

    def action_name(self) -> str:
        return "Replace background" if self.bg_card.path else "Edit photo"

    def ready_text(self) -> str:
        return f"Ready. Click {self.action_name()}."

    def busy(self) -> bool:
        return self.thread is not None and self.thread.isRunning()

    def refresh(self, *_):
        busy = self.busy()
        self.run_btn.setEnabled(self.ready() and not busy)
        self.run_btn.setText("  " + self.action_name())
        self.edit_page.setEnabled(not busy)
        self.tilt_val.setText(f"{self.edit.tilt:+.1f}°".replace("+0.0", "0.0"))
        self.brush_size_val.setText(str(self.brush_size.value()))
        self.undo_btn.setEnabled(bool(self.edit.strokes))
        self.clear_strokes_btn.setEnabled(bool(self.edit.strokes))
        self.size_val.setText(f"{round(self.edit.scale * 100)}%")
        for slider, label in self.tone_sliders:
            label.setText(f"{slider.value():+d}" if slider.value() else "0")
        for key, (slider, label) in self.blend_sliders.items():
            v = slider.value()
            label.setText(f"{v:+d}" if (key in SIGNED and v) else str(v))
        if self.edit.focus_dist < 0:
            self.blend_sliders["focus_dist"][1].setText("Person")
        n = len(self.photos)
        self.collage_save.setEnabled(n >= collage.MIN_PHOTOS and bool(self.out_card.path)
                                     and not busy)
        self.collage_page.setEnabled(not busy)
        self.collage_close.setText("  Discard" if self.collage_dirty else "  Close")
        self.photo_count.setText(
            f"{n} of {collage.MAX_PHOTOS} photos." + (" Add at least one more." if n == 1 else ""))
        fm = QFontMetrics(self.collage_out.font())     # a long path can't wrap: elide it
        self.collage_out.setText(fm.elidedText(f"Saves to {self.out_card.path}", Qt.ElideMiddle, 320)
                                 if self.out_card.path else "Choose a folder to save to.")
        for slider, label in self.collage_sliders.values():
            label.setText(str(slider.value()))
        self.pp_head_val.setText(f"{self.pp_head.value()}%")
        self.pp_save.setEnabled(self.pp is not None and bool(self.out_card.path) and not busy)
        self.pp_page.setEnabled(not busy)
        free = self.collage.layout == collage.FREE
        self.free_hint.setVisible(free)
        self.free_reset.setVisible(free)
        self.collage_sliders["spacing"][0].setEnabled(not free)   # no cells to space

    def on_main(self, path: str):
        try:
            self.view.set_before(load_preview(path, 1800))
        except Exception:
            self.view.set_before(None)
        if not self.out_card.chosen:          # a folder you chose stays for this session;
            self.out_card.set_path(str(Path(path).parent))   # otherwise follow the photo
        self.reveal.hide()
        self.next_btn.hide()
        self.set_status(self.ready_text())
        self.refresh()

    def start_new(self):
        """Back to a fresh start: no photo, no background.
        Only the output folder (and whether you chose it) is kept."""
        if self.busy():
            return
        for card in (self.main_card, self.bg_card):
            card.blockSignals(True)            # plain reset: no "photo picked" handling
            card.clear()
            card.blockSignals(False)
        self.cache = (None, None)              # also frees the last cut-out's memory
        self.last_output = ""
        self.view.set_before(None)
        self.bar_anim.stop()
        self.bar.setValue(0)
        self.reveal.hide()
        self.next_btn.hide()
        self.set_status(START_TEXT)
        self.refresh()

    def on_other(self, *_):
        if self.ready():
            self.set_status(self.ready_text())
        self.refresh()

    def showEvent(self, e):
        super().showEvent(e)
        self.setFocus()               # no card looks "selected" on launch

    def set_status(self, text: str, state: str = ""):
        self.status.setText(text)
        self.status.setProperty("state", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def animate_bar(self, pct: int):
        self.bar_anim.stop()
        self.bar_anim.setDuration(450)
        self.bar_anim.setStartValue(self.bar.value())
        self.bar_anim.setEndValue(pct * 10)
        self.bar_anim.start()

    # ---------------------------------------------------------- background jobs
    FRIENDLY = {"Loading model": "Warming up…", "Loading images": "Opening photos…",
                "Segmenting": "Finding the person…", "Refining": "Cleaning the edges…",
                "Preparing": "Opening editor…", "Filling": "Filling in the background…", "Estimating": "Measuring distances…",
                "Tracing": "Tracing fine hair…", "Rendering": "Making the full-size picture…",
                "Saving": "Saving…", "Removing": "Removing the object…"}

    def run_job(self, fn, on_done, busy_text: str):
        self.reveal.hide()
        self.bar.setValue(0)
        self.set_status(busy_text)
        self.views.currentWidget().set_busy(True, busy_text)
        self.thread = QThread()
        self.worker = Worker(fn)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.on_progress)
        self.worker.done.connect(on_done)
        self.worker.failed.connect(self.on_failed)
        for sig in (self.worker.done, self.worker.failed):
            sig.connect(self.thread.quit)
        self.thread.finished.connect(self.refresh)
        self.thread.start()
        self.refresh()

    def on_progress(self, pct: int, msg: str):
        self.animate_bar(pct)
        self.set_status(msg)
        friendly = next((v for k, v in self.FRIENDLY.items() if msg.startswith(k)), msg)
        self.views.currentWidget().set_busy(True, friendly)

    def on_failed(self, msg: str):
        self.views.currentWidget().set_busy(False)
        self.bar.setValue(0)
        self.set_status("Something went wrong.", "error")
        QMessageBox.critical(self, "Error", msg)

    def start(self):
        """Cut out the subject (or reuse the last cut-out) and open the editor."""
        if not self.ready() or self.busy():
            return
        main, bg = self.main_card.path, (self.bg_card.path or None)
        if self.cache[0] == self.cut_key(main, bg):
            self.enter_edit(self.cache[1])
            return
        self.run_job(self.cut_out_job(main, bg), self.enter_edit, "Starting…")

    @staticmethod
    def cut_key(main: str, bg: str | None) -> tuple:
        return (main, Path(main).stat().st_mtime_ns, bg,
                Path(bg).stat().st_mtime_ns if bg else None)

    def cut_out_job(self, main: str, bg: str | None):
        """Background job: cut out the person (or reuse the last cut-out) -> Prepared."""
        key = self.cut_key(main, bg)

        def job(progress):
            if self.cache[0] == key:
                return self.cache[1]
            if self.segmenter is None:
                progress(2, "Loading model (first run only)…")
                self.segmenter = pipeline.Segmenter.load_default(self.models_dir)
            fine_path = pipeline.find_fine_model(self.models_dir)
            if fine_path and self.fine_model is None:
                progress(3, "Loading model (fine hair)…")
                self.fine_model = pipeline.Segmenter(fine_path)
            depth_path = None if bg else pipeline.DepthEstimator.find(self.models_dir)
            if depth_path and self.depth_model is None:
                self.depth_model = pipeline.DepthEstimator(depth_path)
            prep = pipeline.prepare(main, bg, self.segmenter, progress,
                                    self.depth_model if depth_path else None,
                                    self.fine_model if fine_path else None)
            lama = pipeline.Inpainter.find(self.models_dir)
            if lama and self.inpainter is None:
                progress(97, "Loading model (object removal)…")
                self.inpainter = pipeline.Inpainter(lama)
            prep.inpainter = self.inpainter if lama else None
            self.cache = (key, prep)
            return prep

        return job

    # ---------------------------------------------------------- editor
    def enter_edit(self, prep):
        self.prep, self.pv = prep, prep.preview(1400)
        for key in ("depth", "focus_dist"):
            self.blend_sliders[key][0].setEnabled(prep.depth is not None)
        self.fill_group.buttons()[0].setText("Photo" if prep.keep_bg else "New image")
        remove = self.brush_group.buttons()[2]
        remove.setEnabled(prep.inpainter is not None)
        remove.setToolTip("" if prep.inpainter else "Needs the object removal model "
                          "(lama_fp32.onnx in the models folder).")
        if prep.inpainter is None and self.brush_mode == "remove":
            self.brush_group.buttons()[0].click()
        self.pending = None
        self.editing = True
        self.edit, start_hint = self.good_start(prep)
        self.aspect = None
        for slider, v in ((self.tilt, 0), (self.size, 100)):
            slider.blockSignals(True)
            slider.setValue(v)
            slider.blockSignals(False)
        for b in self.aspect_group.buttons():
            b.setChecked(b.property("aspect") == "Free")
        self.sync_tone_sliders()
        self.sync_blend_sliders()
        self.sync_fill()
        self.view.set_busy(False)
        self.animate_bar(100)
        self.quick_hint.setText(start_hint)
        self.pages.setCurrentIndex(1)
        self.set_tool("adjust")
        self.set_status("Adjust if you like, then Save. Nothing is saved yet.")

    def good_start(self, prep) -> tuple:
        """Settings the editor opens with, so the first view already looks good,
        and the line that says what was done. Reset all goes back to zero."""
        pv = self.pv
        if prep.keep_bg:                       # own background: fix the whole photo alike
            t = pipeline.auto_tone(pv.main)
            if t == (0, 0, 0):
                return pipeline.Edit(), QUICK_HINT
            return (pipeline.Edit(subj_tone=t, bg_tone=t),
                    "We fixed the light and colour of the photo. Change anything you like, "
                    "or press Reset all to undo it.")
        t = pipeline.auto_tone(pv.main, pv.alpha)
        return (pipeline.Edit(feather=20, wrap=25, match=35, subj_tone=t),
                "We gave the person a natural look and fixed their light, so they fit the "
                "new background. Change anything you like, or press Reset all to undo it.")

    def set_tool(self, tool: str):
        """tool: adjust / colors / blend, or crop (last crop target), src or out."""
        if tool == "crop":
            tool = self.crop_target
        self.tool = tool
        tab = "crop" if tool in ("src", "out") else tool
        for b in self.tool_group.buttons():
            b.setChecked(b.property("tool") == tab)
        self.tool_pages.setCurrentIndex([k for k, _ in TOOLS].index(tab))
        if tab == "crop":
            self.crop_target = tool
            self.crop_pages.setCurrentIndex(0 if tool == "out" else 1)
            for b in self.crop_group.buttons():
                b.setChecked(b.property("target") == tool)
        self.render_now()

    def set_edit(self, **changes):
        self.edit = replace(self.edit, **changes)
        own_crop = {"src": "src_crop", "out": "out_crop"}.get(self.tool)
        if set(changes) == {own_crop}:         # the shown image is unchanged by its own crop
            self.view.set_crop(changes[own_crop], self.view.aspect)
        else:
            self.render_timer.start()          # coalesce rapid changes
        self.update_size_label()
        self.refresh()

    def render_now(self):
        if self.pv is None:
            return
        e = self.edit
        if self.tool == "brush":                   # photo, with what is left out tinted red
            img, a = self.pv.photo(e, "main")
            arr = np.asarray(img, np.float32)
            k = a[..., None]
            out = arr * k + (arr * 0.35 + np.array([210, 40, 40], np.float32) * 0.3) * (1.0 - k)
            if self.pending:                       # a removal being painted: blue
                r, pts = self.pending
                m = pipeline.apply_strokes(np.zeros(self.pv.alpha.shape, np.float32),
                                           (("restore", r, tuple(pts)),))[0]
                m = self.pv.orient(e, m)[..., None] * 0.6
                out = out * (1.0 - m) + np.array([40, 110, 255], np.float32) * m
            self.view.brush_r = self.brush_radius() * max(self.pv.main.size)
            self.view.set_image(pil_to_pixmap(Image.fromarray((out + 0.5).astype(np.uint8))),
                                "brush")
        elif self.tool not in ("src", "out"):
            self.view.set_image(pil_to_pixmap(self.pv.render(e)), "move")
        elif self.tool == "out":
            self.view.set_crop(e.out_crop, self.aspect_value())
            self.view.set_image(pil_to_pixmap(self.pv.render(e, crop=False)), "crop")
        else:
            img, _ = self.pv.photo(replace(e, src_crop=(0.0, 0.0, 1.0, 1.0)))
            self.view.set_crop(e.src_crop, None)
            self.view.set_image(pil_to_pixmap(img), "crop")
        self.update_size_label()

    def update_size_label(self):
        if self.prep is not None and self.editing:
            w, h = self.prep.output_size(self.edit)
            self.set_status(f"Picture size {w} × {h} pixels. Nothing is saved until you press Save.")

    # editor actions
    def rotate(self, k: int):
        self.edit = self.edit.rotated(k)
        self.render_now()

    def on_tilt(self, v: int):
        self.set_edit(tilt=v / 10)

    def on_size(self, v: int):
        self.set_edit(scale=v / 100)

    def on_wheel(self, steps: float):
        scale = min(4.0, max(0.1, self.edit.scale * (1.1 ** steps)))
        self.size.setValue(round(scale * 100))          # triggers on_size

    def on_moved(self, fx: float, fy: float):
        l, t, r, b = self.edit.out_crop
        ox, oy = self.edit.offset
        self.set_edit(offset=(ox + fx * (r - l), oy + fy * (b - t)))

    def brush_radius(self) -> float:
        """Brush radius as a fraction of the photo's longer side."""
        return 0.002 + self.brush_size.value() / 100 * 0.08

    def on_brush_size(self, _):
        if self.pv is not None:
            self.view.brush_r = self.brush_radius() * max(self.pv.main.size)
            self.view.update()
        self.refresh()

    def on_painted(self, fx: float, fy: float, new: bool):
        x, y = self.edit.source_point(fx, fy)
        if self.brush_mode == "remove":            # shown now, filled in when you let go
            if new:
                self.pending = (self.brush_radius(), [(x, y)])
            elif self.pending:
                r, pts = self.pending
                if hypot(x - pts[-1][0], y - pts[-1][1]) < r * 0.3:
                    return
                pts.append((x, y))
            else:
                return
            self.render_now()
            return
        strokes = list(self.edit.strokes)
        if new:
            strokes.append((self.brush_mode, self.brush_radius(), ((x, y),)))
        elif strokes:
            mode, r, pts = strokes[-1]
            px, py = pts[-1]
            if hypot(x - px, y - py) < r * 0.3:    # skip points too close to add anything
                return
            strokes[-1] = (mode, r, pts + ((x, y),))
        else:
            return
        self.set_edit(strokes=tuple(strokes))

    def on_paint_done(self):
        """A removal stroke is finished: fill it in on a background thread."""
        if not self.pending or self.busy():
            return
        r, pts = self.pending
        self.pending = None
        strokes = self.edit.strokes + (("remove", r, tuple(pts)),)
        pv = self.pv
        self.render_timer.stop()

        def job(progress):
            progress(30, "Removing")
            pv.removed(tuple(s for s in strokes if s[0] == "remove"))   # fills the cache
            return strokes

        self.run_job(job, self.on_removed, "Removing…")

    def on_removed(self, strokes: tuple):
        self.view.set_busy(False)
        self.animate_bar(100)
        self.set_edit(strokes=strokes)

    def undo_stroke(self):
        if self.editing and self.edit.strokes and not self.busy():
            self.set_edit(strokes=self.edit.strokes[:-1])

    def on_crop(self, rect: tuple):
        self.set_edit(**{("src_crop" if self.tool == "src" else "out_crop"): tuple(rect)})

    def natural_look(self):
        """Quick fix: settings that help the person blend into the background."""
        self.set_edit(feather=20, wrap=25, match=35)
        self.sync_blend_sliders()
        self.quick_hint.setText("Natural look is on. Change it in the Edges and Style tabs.")

    def portrait_blur(self):
        """Quick fix: camera-style background blur; by distance when possible."""
        if self.prep.depth is not None and self.edit.fill == "none":
            self.set_edit(blur=15, depth=70, focus_dist=-1)
        else:
            self.set_edit(blur=55)
        self.sync_blend_sliders()
        self.quick_hint.setText("Portrait blur is on. Change it in the Blur tab.")

    def center_subject(self):
        self.set_edit(offset=self.prep.centering_offset(self.edit))

    def reset_all(self):
        self.edit = pipeline.Edit()
        self.quick_hint.setText(QUICK_HINT)
        for slider, v in ((self.tilt, 0), (self.size, 100)):
            slider.blockSignals(True)
            slider.setValue(v)
            slider.blockSignals(False)
        self.aspect = None
        for b in self.aspect_group.buttons():
            b.setChecked(b.property("aspect") == "Free")
        self.sync_tone_sliders()
        self.sync_blend_sliders()
        self.sync_fill()
        self.render_now()
        self.refresh()

    # colors
    def tone_field(self) -> str:
        return "subj_tone" if self.tone_target == "subj" else "bg_tone"

    def set_tone_target(self, target: str):
        self.tone_target = target
        self.sync_tone_sliders()

    def sync_tone_sliders(self):
        for (slider, _), v in zip(self.tone_sliders, getattr(self.edit, self.tone_field())):
            slider.blockSignals(True)
            slider.setValue(v)
            slider.blockSignals(False)
        self.refresh()

    def on_tone(self, i: int, v: int):
        values = list(getattr(self.edit, self.tone_field()))
        values[i] = v
        self.set_edit(**{self.tone_field(): tuple(values)})

    # blend
    def sync_blend_sliders(self):
        for key, (slider, _) in self.blend_sliders.items():
            v = getattr(self.edit, key)
            if key == "focus_dist" and v < 0:        # "at the subject": show where that is
                v = round((1.0 - self.prep.depth_focus) * 100) if self.prep else 50
            slider.blockSignals(True)
            slider.setValue(v)
            slider.blockSignals(False)
        for field, group in self.chip_groups.items():
            for chip in group.buttons():
                chip.setChecked(chip.property("value") == getattr(self.edit, field))
        self.refresh()

    def reset_fx(self, tab: str):
        """Put one effect tab (blend / blur / looks) back to its defaults."""
        fields = [key for key, *_ in FX[tab]]
        if tab in FX_CHIPS:
            fields.append(FX_CHIPS[tab][0])
        defaults = pipeline.Edit()
        self.set_edit(**{f: getattr(defaults, f) for f in fields})
        self.sync_blend_sliders()

    def sync_fill(self):
        """Background chips and colour buttons follow self.edit."""
        e = self.edit
        for chip in self.fill_group.buttons():
            chip.setChecked(chip.property("fill") == e.fill)
        names = ("Top colour", "Bottom colour") if e.fill == "gradient" else ("Colour", "")
        for b, rgb, name in zip(self.fill_buttons, e.fill_colors, names):
            b.setText("  " + name)
            b.setIcon(QIcon(swatch(rgb, self.c["border"])))
            b.setVisible(e.fill == "gradient" or (e.fill == "color" and name == "Colour"))

    def set_fill(self, fill: str):
        self.set_edit(fill=fill)
        self.sync_fill()

    def pick_fill_color(self, i: int):
        colors = list(self.edit.fill_colors)
        q = QColorDialog.getColor(QColor(*colors[i]), self, "Background colour")
        if q.isValid():
            colors[i] = (q.red(), q.green(), q.blue())
            self.set_edit(fill_colors=tuple(colors))
            self.sync_fill()

    def reset_tone(self):
        self.set_edit(subj_tone=(0, 0, 0), bg_tone=(0, 0, 0))
        self.sync_tone_sliders()

    def aspect_value(self) -> float | None:
        if self.aspect == "orig":
            w, h = self.prep.output_size(replace(self.edit, out_crop=(0.0, 0.0, 1.0, 1.0)))
            return w / h
        return self.aspect

    def set_aspect(self, name: str):
        self.aspect = dict(ASPECTS)[name]
        ratio = self.aspect_value()
        rect = (0.0, 0.0, 1.0, 1.0)
        if ratio:
            w, h = self.prep.output_size(replace(self.edit, out_crop=(0.0, 0.0, 1.0, 1.0)))
            frame = w / h
            cw, ch = (ratio / frame, 1.0) if frame > ratio else (1.0, frame / ratio)
            rect = ((1 - cw) / 2, (1 - ch) / 2, (1 + cw) / 2, (1 + ch) / 2)
        self.edit = replace(self.edit, out_crop=rect)
        self.render_now()

    def reset_out_crop(self):
        for b in self.aspect_group.buttons():
            b.setChecked(b.property("aspect") == "Free")
        self.set_aspect("Free")

    def peek(self, on: bool):
        self.view.peek = on
        self.view.update()

    def leave_edit(self):
        self.editing = False
        self.prep = self.pv = None
        self.pages.setCurrentIndex(0)
        self.view.set_busy(False)

    def discard(self):
        self.leave_edit()
        try:
            self.view.set_before(load_preview(self.main_card.path, 1800))
        except Exception:
            self.view.set_before(None)
        self.bar.setValue(0)
        self.next_btn.show()
        self.set_status("Discarded. Nothing was saved.")

    def save(self):
        if self.busy() or self.prep is None:
            return
        prep, edit = self.prep, self.edit
        main, out_dir = self.main_card.path, self.out_card.path

        def job(progress):
            progress(20, "Rendering full size")
            img = prep.render(edit)
            progress(85, "Saving")
            return str(pipeline.save_jpeg(img, main, out_dir, prep.exif, prep.icc,
                                          prep.suffix_for(edit)))

        self.run_job(job, self.on_saved, "Saving…")

    def save_png(self):
        if self.busy() or self.prep is None:
            return
        prep, edit = self.prep, self.edit
        main, out_dir = self.main_card.path, self.out_card.path

        def job(progress):
            progress(20, "Rendering full size")
            img = prep.render_cutout(edit)
            progress(85, "Saving")
            return str(pipeline.save_png(img, main, out_dir, prep.icc))

        self.run_job(job, self.on_png_saved, "Saving…")

    def on_png_saved(self, out: str):
        """The editor stays open: the PNG is an extra, not the result."""
        self.last_output = out
        self.view.set_busy(False)
        self.animate_bar(100)
        self.set_status(f"✓  Saved the person only as {Path(out).name}", "ok")
        self.reveal.show()

    def on_saved(self, out: str):
        self.last_output = out
        self.leave_edit()
        self.animate_bar(100)
        try:
            self.view.set_before(load_preview(self.main_card.path, 1800))
            self.view.set_after(load_preview(out, 1800))
        except Exception:
            pass
        self.set_status(f"✓  Saved as {Path(out).name}", "ok")
        self.next_btn.show()
        self.reveal.show()

    def show_in_folder(self):
        if self.last_output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.last_output).parent)))

    # ---------------------------------------------------------- passport
    def enter_passport(self):
        """Passport photo from the main photo: cut out, find the face, place it."""
        if self.busy():
            return
        if not self.main_card.path:
            self.main_card.open_picker()
            if not self.main_card.path:
                return
        main = self.main_card.path
        cut = self.cut_out_job(main, None)

        def job(progress):
            prep = cut(progress)
            found = passport.FaceFinder.find(self.models_dir)
            if found and self.face_finder is None:
                progress(97, "Loading model (face finder)…")
                self.face_finder = passport.FaceFinder(found)
            faces = self.face_finder.faces(np.asarray(prep.main)) if found else []
            head = passport.find_head(prep.alpha, faces)
            person = Image.fromarray(pipeline.tone(prep.fg, pipeline.auto_tone(prep.fg,
                                                                              prep.alpha)))
            return prep, head, person

        self.reveal.hide()
        self.next_btn.hide()
        self.pages.setCurrentIndex(3)
        self.views.setCurrentIndex(2)
        self.run_job(job, self.on_pp_ready, "Starting…")

    def on_pp_ready(self, result):
        self.pp = result
        self.pp_view.set_busy(False)
        self.animate_bar(100)
        self.pp_note.setText(
            "The face was found and placed for you. Check it, then Save." if result[1].found
            else "No face was found, so the person was placed by a guess. Please drag and "
                 "scroll until the head fits the lines.")
        self.reset_pp()

    def set_pp_spec(self, key: str):
        self.pp_spec = key
        self.show_pp()

    def reset_pp(self):
        self.pp_zoom, self.pp_shift = 1.0, (0.0, 0.0)
        self.pp_head.blockSignals(True)
        self.pp_head.setValue(100)
        self.pp_head.blockSignals(False)
        self.show_pp()

    def on_pp_head(self, v: int):
        self.pp_zoom = v / 100
        self.show_pp()

    def on_pp_wheel(self, steps: float):
        self.pp_head.setValue(round(min(1.2, max(0.8, self.pp_zoom * 1.03 ** steps)) * 100))

    def on_pp_moved(self, fx: float, fy: float):
        self.pp_shift = (self.pp_shift[0] + fx, self.pp_shift[1] + fy)
        self.show_pp()

    def show_pp(self):
        if self.pp is None:
            self.refresh()
            return
        prep, head, person = self.pp
        spec = passport.SPECS[self.pp_spec]
        scale = 1200 / passport.px(max(spec.w_mm, spec.h_mm))     # preview: about 1200 px
        img = np.array(passport.render(person, prep.alpha, head, spec, self.pp_zoom,
                                       self.pp_shift, scale))
        for i, y in enumerate(passport.guides(spec, img.shape)):  # dashed guide lines
            for x in range(0, img.shape[1], 24):
                cv2.line(img, (x, y), (x + 12, y), (0, 150, 255) if i else (255, 80, 80), 2)
        self.pp_view.set_image(pil_to_pixmap(Image.fromarray(img)), "move")
        self.set_status(f"{spec.label}: {passport.px(spec.w_mm)} × {passport.px(spec.h_mm)} "
                        "pixels at 300 dots per inch. Nothing is saved until you press Save.")
        self.refresh()

    def save_passport(self):
        if self.busy() or self.pp is None or not self.out_card.path:
            return
        prep, head, person = self.pp
        spec, zoom, shift = passport.SPECS[self.pp_spec], self.pp_zoom, self.pp_shift
        main, out_dir = self.main_card.path, self.out_card.path

        def job(progress):
            progress(40, "Saving")
            img = passport.render(person, prep.alpha, head, spec, zoom, shift)
            return str(pipeline._save_new(img, main, out_dir, "_passport", ".jpg", "JPEG",
                                          quality=95, dpi=(passport.DPI, passport.DPI)))

        self.run_job(job, self.on_pp_saved, "Saving…")

    def on_pp_saved(self, out: str):
        self.last_output = out
        self.pp_view.set_busy(False)
        self.animate_bar(100)
        self.set_status(f"✓  Saved as {Path(out).name}", "ok")
        self.reveal.show()

    def close_passport(self):
        if self.busy():
            return
        self.pp = None
        self.pp_view.set_before(None)              # empty preview
        self.pages.setCurrentIndex(0)
        self.views.setCurrentIndex(0)
        self.bar.setValue(0)
        self.set_status(self.ready_text() if self.ready() else START_TEXT)
        self.refresh()

    # ---------------------------------------------------------- collage
    def enter_collage(self):
        if self.busy():
            return
        self.reveal.hide()
        self.next_btn.hide()
        self.bar.setValue(0)
        self.pages.setCurrentIndex(2)
        self.views.setCurrentIndex(1)
        self.fill_layouts()
        self.show_collage()

    def pick_photos(self):
        start = str(Path(self.photos[-1][0]).parent) if self.photos else ""
        paths, _ = QFileDialog.getOpenFileNames(self, "Add photos", start, JPEG_FILTER)
        if paths:
            self.add_photos(paths)

    def add_photos(self, paths: list):
        if self.busy():
            return
        have = {p for p, _ in self.photos}
        new = list(dict.fromkeys(p for p in paths
                                 if Path(p).suffix.lower() in JPEG_EXT and p not in have))
        room = collage.MAX_PHOTOS - len(self.photos)
        if len(new) > room:
            QMessageBox.information(self, "Collage is full",
                                    f"A collage holds up to {collage.MAX_PHOTOS} photos. "
                                    + (f"Only the first {room} were added." if room else ""))
            new = new[:room]
        if not new:
            return

        def job(progress):
            out = []
            for i, path in enumerate(new):
                progress(100 * i // len(new), "Loading images")
                img = pipeline.load_image(path)[0]     # read-only
                img.thumbnail((COLLAGE_PREVIEW, COLLAGE_PREVIEW), Image.Resampling.LANCZOS)
                out.append((path, img))
            return out

        self.run_job(job, self.on_photos, "Opening photos…")

    def on_photos(self, loaded: list):
        self.photos += loaded
        n = len(self.photos)
        if not self.out_card.chosen:           # same rule as the main photo
            self.out_card.set_path(str(Path(self.photos[0][0]).parent))
        if n >= collage.MIN_PHOTOS:                # Free stays Free; a grid gets the new count's default
            layout = collage.FREE if self.collage.layout == collage.FREE else collage.LAYOUTS[n][0]
            self.collage = replace(self.collage, layout=layout, order=list(range(n)), views=[])
        self.collage_dirty = True
        self.collage_view.set_busy(False)
        self.animate_bar(100)
        self.fill_layouts()
        self.fill_captions()
        self.show_collage()

    def clear_photos(self):
        if self.busy():
            return
        self.photos = []
        self.collage_dirty = False
        self.collage = replace(self.collage, captions=[], shapes=[], free=[],
                               layout=collage.LAYOUTS[2][0], order=[], views=[])
        self.fill_layouts()
        self.fill_captions()
        self.show_collage()

    def fill_layouts(self):
        for b in self.layout_group.buttons():
            self.layout_group.removeButton(b)
            b.deleteLater()
        layouts = collage.LAYOUTS.get(len(self.photos), [])
        for i, layout in enumerate(layouts + [collage.FREE] if layouts else []):
            chip = QPushButton(objectName="chip", checkable=True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setProperty("value", layout)
            ic = QIcon(layout_icon(layout, self.c["muted"]))
            ic.addPixmap(layout_icon(layout, "#FFFFFF"), QIcon.Normal, QIcon.On)
            chip.setIcon(ic)
            chip.setIconSize(QSize(40, 28))
            chip.setMinimumHeight(44)
            chip.setToolTip("Free: place, size and rotate each photo" if layout == collage.FREE
                            else "")
            chip.setChecked(layout == self.collage.layout)
            self.layout_group.addButton(chip)
            self.layout_grid.addWidget(chip, i // 3, i % 3)

    def fill_captions(self):
        """Shape picker and caption box per photo, in the order the photos were added."""
        host = self.caption_host
        for w in host.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            w.deleteLater()
        caps, shapes = self.collage.captions, self.collage.shapes
        for i, (_, img) in enumerate(self.photos):
            row = QWidget(host, objectName="page")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(8)
            thumb = QLabel()
            thumb.setPixmap(rounded(pil_to_pixmap(img), 36, 8))
            edit = QLineEdit(caps[i] if i < len(caps) else "", maxLength=40,
                             placeholderText=f"Caption for photo {i + 1}")
            edit.textChanged.connect(lambda t, i=i: self.set_per_photo("captions", i, t, ""))
            pick = QComboBox(toolTip="Frame shape")
            pick.setAccessibleName(f"Frame shape for photo {i + 1}")
            for key, name in collage.SHAPES.items():         # icons only, names as tooltips
                pick.addItem(QIcon(shape_icon(key, self.c["text"])), "", key)
                pick.setItemData(pick.count() - 1, name, Qt.ToolTipRole)
            pick.setIconSize(QSize(20, 20))
            pick.setFixedWidth(64)
            pick.setCurrentIndex(max(0, pick.findData(shapes[i] if i < len(shapes) else "rect")))
            pick.currentIndexChanged.connect(
                lambda _, i=i, pick=pick: self.set_per_photo("shapes", i, pick.currentData(), "rect"))
            rl.addWidget(thumb)
            rl.addWidget(pick)
            rl.addWidget(edit, 1)
            host.layout().addWidget(row)

    def set_per_photo(self, name: str, i: int, value, default):
        """Set one photo's caption or shape; the list is padded to all photos."""
        values = list(getattr(self.collage, name))
        values += [default] * (len(self.photos) - len(values))
        values[i] = value
        self.set_collage(**{name: values})

    def set_collage(self, **changes):
        self.collage = replace(self.collage, **changes)
        if len(self.photos) >= collage.MIN_PHOTOS:
            self.collage_dirty = True
        self.collage_timer.start()                # coalesce rapid changes
        self.refresh()

    def set_collage_bg(self, name: str):
        rgb = dict(COLLAGE_BGS).get(name)
        if rgb is None:                           # Custom…
            q = QColorDialog.getColor(QColor(*self.collage.bg), self, "Background colour")
            if not q.isValid():
                return
            rgb = (q.red(), q.green(), q.blue())
        self.set_collage(bg=rgb)

    def set_collage_px(self, px: int):
        self.collage_px = px
        self.show_collage()

    def show_collage(self):
        if len(self.photos) < collage.MIN_PHOTOS:
            self.collage_view.show_collage(None, [], 1)
            self.collage_size = (1, 1)
            self.set_status(f"Add {collage.MIN_PHOTOS} to {collage.MAX_PHOTOS} photos.")
        else:
            imgs, c = [img for _, img in self.photos], self.collage
            pic = collage.render(imgs, c, COLLAGE_PREVIEW)
            self.collage_size = pic.size
            if c.layout == collage.FREE:
                polys = [it[6] for it in collage.free_items(c, [i.size for i in imgs], pic.size)]
            else:
                polys = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                         for x0, y0, x1, y1 in collage.cell_rects(c, pic.size)]
            self.collage_view.show_collage(pil_to_pixmap(pic), polys, pic.width,
                                           c.layout == collage.FREE)
            w, h = collage.canvas_size(self.collage.aspect, self.collage_px)
            if self.collage_dirty:
                self.set_status(f"Collage size {w} × {h} pixels. Nothing is saved until "
                                "you press Save.")
        self.refresh()

    def set_place(self, cell: int, change):
        """FREE layout: replace one photo's (x, y, width, angle) with change(place)."""
        idx, n = self.collage.order[cell], len(self.photos)
        free = collage.places(self.collage, n)
        free[idx] = change(*free[idx])
        self.set_collage(free=free)

    def on_cell_turn(self, cell: int, steps: float):
        self.set_place(cell, lambda x, y, w, a: (x, y, w, (a + 3 * steps + 180) % 360 - 180))

    def on_cell_raise(self, cell: int):
        order = list(self.collage.order)
        order.append(order.pop(cell))
        self.set_collage(order=order)

    def on_cell_pan(self, cell: int, dx: float, dy: float):
        idx = self.collage.order[cell]
        if self.collage.layout == collage.FREE:
            x0, y0, x1, y1 = collage.photo_area(self.collage, self.collage_size)
            self.set_place(cell, lambda x, y, w, a: (min(1.0, max(0.0, x + dx / (x1 - x0))),
                                                     min(1.0, max(0.0, y + dy / (y1 - y0))), w, a))
            return
        rect = collage.cell_rects(self.collage, self.collage_size)[cell]
        x0, y0, x1, y1 = collage.frame_box(self.collage, rect, idx)
        photo = self.photos[idx][1]
        views = list(self.collage.views)
        views[cell] = collage.pan(photo.size, (x1 - x0, y1 - y0), views[cell], dx, dy)
        self.set_collage(views=views)

    def on_cell_zoom(self, cell: int, steps: float):
        if self.collage.layout == collage.FREE:
            self.set_place(cell, lambda x, y, w, a: (x, y, min(1.5, max(0.1, w * 1.1 ** steps)), a))
            return
        views = list(self.collage.views)
        zoom, px, py = views[cell]
        views[cell] = (min(4.0, max(1.0, zoom * 1.1 ** steps)), px, py)
        self.set_collage(views=views)

    def on_cell_swap(self, a: int, b: int):
        order, views = list(self.collage.order), list(self.collage.views)
        order[a], order[b] = order[b], order[a]
        views[a] = views[b] = (1.0, 0.5, 0.5)
        self.set_collage(order=order, views=views)

    def save_collage(self):
        if self.busy() or len(self.photos) < collage.MIN_PHOTOS or not self.out_card.path:
            return
        c, px, out_dir = self.collage, self.collage_px, self.out_card.path
        paths = [p for p, _ in self.photos]

        def job(progress):
            full = []
            for i, path in enumerate(paths):
                progress(5 + 60 * i // len(paths), "Loading images")
                full.append(pipeline.load_image(path)[0])          # read-only
            progress(70, "Rendering full size")
            img = collage.render(full, c, px)
            progress(90, "Saving")
            # named after the photo in the first cell; never overwrites anything
            return str(pipeline.save_jpeg(img, paths[c.order[0]], out_dir, suffix="_collage"))

        self.run_job(job, self.on_collage_saved, "Saving…")

    def on_collage_saved(self, out: str):
        self.last_output = out
        self.collage_dirty = False
        self.collage_view.set_busy(False)
        self.animate_bar(100)
        self.set_status(f"✓  Saved as {Path(out).name}", "ok")
        self.reveal.show()
        self.refresh()

    def close_collage(self):
        if self.busy():
            return
        if self.collage_dirty and QMessageBox.question(
                self, "Discard this collage?",
                "The collage has not been saved. Discard it?") != QMessageBox.Yes:
            return
        self.photos = []
        self.collage_dirty = False
        self.collage = collage.Collage(collage.LAYOUTS[2][0])
        self.collage_px = 3000
        d = self.collage
        for key, (slider, _) in self.collage_sliders.items():
            slider.blockSignals(True)
            slider.setValue(getattr(d, key))
            slider.blockSignals(False)
        self.title_edit.blockSignals(True)
        self.title_edit.clear()
        self.title_edit.blockSignals(False)
        self.fill_captions()
        for group, value in ((self.shape_group, d.aspect), (self.bg_group, "White"),
                             (self.collage_look, d.look), (self.size_group, self.collage_px),
                             (self.title_pos_group, d.title_pos), (self.font_group, d.font),
                             (self.title_color_group, d.text_color)):
            for chip in group.buttons():
                chip.setChecked(chip.property("value") == value)
        self.collage_view.show_collage(None, [], 1)
        self.pages.setCurrentIndex(0)
        self.views.setCurrentIndex(0)
        self.bar.setValue(0)
        self.set_status(self.ready_text() if self.ready() else START_TEXT)
        self.refresh()

    def closeEvent(self, e):
        if self.busy():
            QMessageBox.information(self, "Please wait", "Still working. Try again in a moment.")
            e.ignore()
            return
        if self.collage_dirty:
            answer = QMessageBox.question(self, "Discard this collage?",
                                          "The collage has not been saved. Close anyway?")
            if answer != QMessageBox.Yes:
                e.ignore()
                return
        if self.editing:
            answer = QMessageBox.question(self, "Discard this edit?",
                                          "The edited picture has not been saved. Close anyway?")
            if answer != QMessageBox.Yes:
                e.ignore()
                return
        e.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow()
    w.resize(1200, 800)
    w.show()
    sys.exit(app.exec())
