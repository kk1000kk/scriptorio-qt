"""Image view with zoom, pan and adjustments."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from .adjustments import Adjustments, apply_to_image

MIN_ZOOM = 0.02
MAX_ZOOM = 16.0
ZOOM_STEP = 1.25


class ImageView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._item = QGraphicsPixmapItem()
        self._item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        scene = QGraphicsScene(self)
        scene.addItem(self._item)
        self.setScene(scene)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image: QImage | None = None
        self.adjustments = Adjustments()
        self.rotation = 0  # degrees clockwise: 0, 90, 180 or 270. The image file does not change.
        # A slider sends many values. Render one time for each burst.
        self._render_timer = QTimer(self, singleShot=True, interval=30)
        self._render_timer.timeout.connect(self._render)

    def has_image(self) -> bool:
        return self._image is not None

    def set_image(self, image: QImage, keep_zoom: bool = False) -> None:
        self._image = image
        self._render()
        self.scene().setSceneRect(self._item.boundingRect())
        if not keep_zoom:
            self.fit()

    def set_adjustments(self, adjustments: Adjustments) -> None:
        self.adjustments = adjustments
        self._render_timer.start()

    def _render(self) -> None:
        if self._image is not None:
            image = apply_to_image(self._image, self.adjustments)
            if self.rotation:
                image = image.transformed(QTransform().rotate(self.rotation))
            self._item.setPixmap(QPixmap.fromImage(image))

    def rotate_by(self, degrees: int) -> None:
        """Turn the view of the image by a multiple of 90 degrees. The image file does not change."""
        self.rotation = (self.rotation + degrees) % 360
        if self._image is not None:
            self._render()
            self.scene().setSceneRect(self._item.boundingRect())
            self.fit()

    def zoom(self) -> float:
        return self.transform().m11()

    def can_zoom_in(self) -> bool:
        return self.has_image() and self.zoom() < MAX_ZOOM

    def can_zoom_out(self) -> bool:
        return self.has_image() and self.zoom() > MIN_ZOOM

    def zoom_by(self, factor: float, under_mouse: bool = False) -> None:
        if not self.has_image():
            return
        target = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom() * factor))
        anchor = QGraphicsView.ViewportAnchor
        self.setTransformationAnchor(anchor.AnchorUnderMouse if under_mouse else anchor.AnchorViewCenter)
        ratio = target / self.zoom()
        self.scale(ratio, ratio)

    def zoom_in(self) -> None:
        self.zoom_by(ZOOM_STEP)

    def zoom_out(self) -> None:
        self.zoom_by(1 / ZOOM_STEP)

    def fit(self) -> None:
        if self.has_image():
            self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)

    def actual_size(self) -> None:
        self.resetTransform()

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(ZOOM_STEP ** (event.angleDelta().y() / 120), under_mouse=True)
            event.accept()
        else:
            super().wheelEvent(event)
