"""The thumbnail as a canvas: every layer is a handle the owner can move, resize, turn or hide.

The picture itself is always the real render (no approximation): a gesture moves the layer's
outline live and, once finished, is emitted ONCE in 1920x1080 master pixels; the page then
re-renders. Mouse: drag a layer to move it, drag its corner square or use the wheel to resize.
Keys: arrows nudge (Shift: more), + / - resize, [ / ] turn, Delete hides, Esc deselects.
"""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from media_house.modules.control_center.application.creative_studio import LayerRow

_MASTER_W = 1920.0
_MASTER_H = 1080.0
_HANDLE = 12.0
#: A gesture is emitted this long after the last wheel step or key press (one render, not ten).
_SETTLE_MS = 400
_NUDGE = 10.0
_STEP = 1.1
_TURN = 5.0
#: Review findings on the canvas, by severity (outline colour).
_SEVERITY_COLOURS = {
    "critical": QColor("#FF3B30"),
    "high": QColor("#FF9500"),
    "medium": QColor("#FFD60A"),
    "low": QColor("#8E8E93"),
}
type Finding = tuple[tuple[int, int, int, int], str, str]


class LayerCanvas(QWidget):
    #: layer name, dx, dy (master pixels as shown), scale factor, turn (degrees, counter-clockwise)
    gesture = Signal(str, float, float, float, float)
    hide_requested = Signal(str)
    selection_changed = Signal(str)

    def __init__(self, minimum: QSize, accessible_name: str) -> None:
        super().__init__()
        self.setMinimumSize(minimum)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(accessible_name)
        self.setToolTip(
            "Drag a layer to move it · corner or mouse wheel to resize · [ ] to turn · "
            "Delete to hide"
        )
        self._pixmap = QPixmap()
        self._layers: tuple[LayerRow, ...] = ()
        #: Review findings drawn over the picture: (box, severity, short text).
        self._findings: tuple[Finding, ...] = ()
        self._focus = -1
        self._selected = ""
        self._interactive = True
        # the pending gesture (shown live, emitted when finished)
        self._dx = self._dy = self._turn = 0.0
        self._scale = 1.0
        self._drag: str = ""  # "move" | "resize" | ""
        self._press = QPointF()
        self._base = (0.0, 0.0, 1.0)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(_SETTLE_MS)
        self._settle.timeout.connect(self._emit)

    # --- content -------------------------------------------------------------------------------

    def show_picture(self, path: str | None, layers: tuple[LayerRow, ...] = ()) -> None:
        self._pixmap = QPixmap(path) if path else QPixmap()
        self._layers = tuple(r for r in layers if r.box is not None)
        self._drag = ""
        self._clear_pending()
        if not any(r.name == self._selected for r in self._layers):
            self.select("")
        self.update()

    def show_findings(self, findings: tuple[Finding, ...], focus: int = -1) -> None:
        """The review's defect overlay (empty clears); ``focus`` highlights one of them."""
        self._findings = findings
        self._focus = focus
        self.update()

    def show_file(self, path: str | None) -> None:
        self.show_picture(path)

    def has_picture(self) -> bool:
        return not self._pixmap.isNull()

    @property
    def selected(self) -> str:
        return self._selected

    def select(self, name: str) -> None:
        if name != self._selected:
            self._flush()
            self._selected = name
            self.selection_changed.emit(name)
            self.update()

    def set_interactive(self, on: bool) -> None:
        """Off while a render runs: a gesture on a stale picture would be lost."""
        self._interactive = on
        if not on:
            self._drag = ""
            self._clear_pending()
            self.update()

    # --- geometry ------------------------------------------------------------------------------

    def _frame(self) -> QRectF:
        w, h = float(self.width()), float(self.height())
        f = min(w / _MASTER_W, h / _MASTER_H)
        return QRectF(
            (w - _MASTER_W * f) / 2, (h - _MASTER_H * f) / 2, _MASTER_W * f, _MASTER_H * f
        )

    def _factor(self) -> float:
        return self._frame().width() / _MASTER_W

    def _rect(self, row: LayerRow, *, pending: bool) -> QRectF:
        frame, f = self._frame(), self._factor()
        x0, y0, x1, y1 = row.box or (0, 0, 0, 0)
        r = QRectF(frame.x() + x0 * f, frame.y() + y0 * f, (x1 - x0) * f, (y1 - y0) * f)
        if pending and row.name == self._selected:
            c = r.center() + QPointF(self._dx * f, self._dy * f)
            w, h = r.width() * self._scale, r.height() * self._scale
            r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
        return r

    def _row(self, name: str) -> LayerRow | None:
        return next((r for r in self._layers if r.name == name), None)

    def _hit(self, p: QPointF) -> str:
        """The topmost layer under the point (the list is in draw order, words last)."""
        for row in reversed(self._layers):
            if self._rect(row, pending=False).contains(p):
                return row.name
        return ""

    def _on_handle(self, p: QPointF) -> bool:
        row = self._row(self._selected)
        if row is None:
            return False
        corner = self._rect(row, pending=True).bottomRight()
        return abs(p.x() - corner.x()) <= _HANDLE and abs(p.y() - corner.y()) <= _HANDLE

    # --- painting ------------------------------------------------------------------------------

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        frame = self._frame()
        if self._pixmap.isNull():
            painter.setPen(self.palette().color(self.foregroundRole()))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Your thumbnail appears here.\nDrag its parts to place them by hand.",
            )
            return
        painter.drawPixmap(frame, self._pixmap, QRectF(self._pixmap.rect()))
        self._paint_findings(painter)
        faint = QPen(QColor(255, 255, 255, 70), 1, Qt.PenStyle.DashLine)
        strong = QPen(QColor("#2E9BFF"), 2)
        for row in self._layers:
            selected = row.name == self._selected
            painter.setPen(strong if selected else faint)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            r = self._rect(row, pending=True)
            painter.drawRect(r)
            if selected:
                painter.setBrush(QColor("#2E9BFF"))
                corner = r.bottomRight()
                painter.drawRect(
                    QRectF(corner.x() - _HANDLE / 2, corner.y() - _HANDLE / 2, _HANDLE, _HANDLE)
                )
                painter.setPen(QColor(255, 255, 255))
                turn = f" · turn {self._turn:+.0f}°" if self._turn else ""
                painter.drawText(r.topLeft() + QPointF(4, -4), f"{row.label}{turn}")

    def _paint_findings(self, painter: QPainter) -> None:
        frame, f = self._frame(), self._factor()
        for i, (box, severity, text) in enumerate(self._findings):
            if self._focus >= 0 and i != self._focus:
                continue
            colour = QColor(_SEVERITY_COLOURS.get(severity, QColor("#FFD60A")))
            x0, y0, x1, y1 = box
            r = QRectF(frame.x() + x0 * f, frame.y() + y0 * f, (x1 - x0) * f, (y1 - y0) * f)
            r = r.intersected(frame)
            fill = QColor(colour)
            fill.setAlpha(60 if i == self._focus else 28)
            painter.setBrush(fill)
            painter.setPen(QPen(colour, 3 if i == self._focus else 2))
            painter.drawRect(r)
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(r.adjusted(4, 2, -4, -2), Qt.AlignmentFlag.AlignLeft, text)
        painter.setBrush(Qt.BrushStyle.NoBrush)

    # --- mouse ---------------------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 (Qt API)
        if not self._interactive or self._pixmap.isNull():
            return
        p = event.position()
        self.setFocus()
        if self._on_handle(p):
            self._drag = "resize"
        else:
            name = self._hit(p)
            self.select(name)
            self._drag = "move" if name else ""
        self._press = p
        self._base = (self._dx, self._dy, self._scale)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 (Qt API)
        p = event.position()
        if not self._drag:
            self.setCursor(
                Qt.CursorShape.SizeFDiagCursor
                if self._on_handle(p)
                else Qt.CursorShape.OpenHandCursor
                if self._hit(p)
                else Qt.CursorShape.ArrowCursor
            )
            return
        f = self._factor()
        bx, by, bs = self._base
        if self._drag == "move":
            self._dx = bx + (p.x() - self._press.x()) / f
            self._dy = by + (p.y() - self._press.y()) / f
        else:
            row = self._row(self._selected)
            if row is None:
                return
            r = self._rect(row, pending=False)
            centre = r.center() + QPointF(bx * f, by * f)
            start = max(1.0, _dist(self._press, centre))
            self._scale = max(0.25, min(3.0, bs * _dist(p, centre) / start))
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 (Qt API)
        if self._drag:
            self._drag = ""
            self._emit()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 (Qt API)
        if not self._interactive or not self._selected:
            return
        steps = event.angleDelta().y() / 120
        if steps:
            self._scale = max(0.25, min(3.0, self._scale * _STEP**steps))
            self._settle.start()
            self.update()

    # --- keys ----------------------------------------------------------------------------------

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 (Qt API)
        if not self._interactive or not self._selected:
            super().keyPressEvent(event)
            return
        k = Qt.Key(event.key())
        step = _NUDGE * (5 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)
        moves = {
            Qt.Key.Key_Left: (-step, 0.0),
            Qt.Key.Key_Right: (step, 0.0),
            Qt.Key.Key_Up: (0.0, -step),
            Qt.Key.Key_Down: (0.0, step),
        }
        if k in moves:
            self._dx += moves[k][0]
            self._dy += moves[k][1]
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._scale = min(3.0, self._scale * _STEP)
        elif k == Qt.Key.Key_Minus:
            self._scale = max(0.25, self._scale / _STEP)
        elif k == Qt.Key.Key_BracketLeft:
            self._turn += _TURN
        elif k == Qt.Key.Key_BracketRight:
            self._turn -= _TURN
        elif k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self._clear_pending()
            self.hide_requested.emit(self._selected)
            return
        elif k == Qt.Key.Key_Escape:
            self.select("")
            return
        else:
            super().keyPressEvent(event)
            return
        self._settle.start()
        self.update()

    # --- toolbar helpers (the page's buttons) --------------------------------------------------

    def nudge(self, *, scale: float = 1.0, turn: float = 0.0) -> None:
        if not self._interactive or not self._selected:
            return
        self._scale = max(0.25, min(3.0, self._scale * scale))
        self._turn += turn
        self._settle.start()
        self.update()

    # --- emitting ------------------------------------------------------------------------------

    def _flush(self) -> None:
        if self._settle.isActive():
            self._settle.stop()
            self._emit()

    def _emit(self) -> None:
        self._settle.stop()
        if not self._interactive:
            self._clear_pending()
            self.update()
            return
        moved = abs(self._dx) >= 1 or abs(self._dy) >= 1
        changed = moved or abs(self._scale - 1.0) > 0.005 or abs(self._turn) > 0.05
        if self._selected and changed:
            self.gesture.emit(self._selected, self._dx, self._dy, self._scale, self._turn)
        else:
            self._clear_pending()
            self.update()

    def _clear_pending(self) -> None:
        self._settle.stop()
        self._dx = self._dy = self._turn = 0.0
        self._scale = 1.0


def _dist(a: QPointF, b: QPointF) -> float:
    return float(((a.x() - b.x()) ** 2 + (a.y() - b.y()) ** 2) ** 0.5)
