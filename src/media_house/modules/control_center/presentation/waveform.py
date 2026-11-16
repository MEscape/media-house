"""A passive waveform of a cut preview: it only draws what the application computed (min/max
peaks per bucket, the removal, the kept beat and the word edges)."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPalette, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from media_house.modules.control_center.application.cut_review import CutPreview

#: Fixed hues so "removed" and "kept" read the same in light and dark themes; the legend next to
#: the widget says the same in words (never colour alone).
CUT_COLOUR = QColor(220, 60, 60, 90)
KEPT_COLOUR = QColor(40, 170, 90, 90)


class WaveformView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._preview: CutPreview | None = None
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Waveform of the cut and its context")

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(600, 140)

    def set_preview(self, preview: CutPreview | None) -> None:
        self._preview = preview
        if preview is None:
            self.setAccessibleDescription("No preview")
        else:
            w = preview.window
            self.setAccessibleDescription(
                f"Removed {w.cut_start:.3f} to {w.cut_end:.3f} s "
                f"of {w.start:.3f} to {w.end:.3f} s; "
                f"{len(preview.kept)} kept beat part(s)."
            )
        self.update()

    def x_of(self, seconds: float) -> float:
        """Where a moment of the recording is drawn (for tests and the drawing alike)."""
        if self._preview is None:
            return 0.0
        w = self._preview.window
        span = max(w.end - w.start, 1e-9)
        return (seconds - w.start) / span * self.width()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        palette = self.palette()
        painter.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        preview = self._preview
        if preview is None or not preview.peaks:
            painter.setPen(palette.color(QPalette.ColorRole.PlaceholderText))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No preview")
            painter.end()
            return
        height = self.height()
        w = preview.window
        for start, end in preview.kept:
            painter.fillRect(self._band(start, end), KEPT_COLOUR)
        painter.fillRect(self._band(w.cut_start, w.cut_end), CUT_COLOUR)

        mid, half = height / 2, height / 2 - 2
        step = self.width() / len(preview.peaks)
        painter.setPen(QPen(palette.color(QPalette.ColorRole.Text), 1))
        for i, (low, high) in enumerate(preview.peaks):
            x = (i + 0.5) * step
            painter.drawLine(QPointF(x, mid - high * half), QPointF(x, mid - low * half))

        edges = QPen(palette.color(QPalette.ColorRole.Mid), 1, Qt.PenStyle.DotLine)
        painter.setPen(edges)
        for word in preview.words:
            for t in (word.start, word.end):
                if w.start <= t <= w.end:
                    painter.drawLine(QPointF(self.x_of(t), 0), QPointF(self.x_of(t), 8))
        painter.end()

    def _band(self, start: float, end: float) -> QRectF:
        left, right = self.x_of(start), self.x_of(end)
        return QRectF(left, 0, max(1.0, right - left), self.height())
