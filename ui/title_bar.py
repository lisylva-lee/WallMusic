"""标题栏 - 简洁设计"""

from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt, QPoint, pyqtSignal


class TitleBar(QWidget):
    settings_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self._mouse_pressed = False
        self._mouse_pos = QPoint()
        self.setFixedHeight(48)
        self.setObjectName("titleBar")
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 10, 0)
        layout.setSpacing(0)

        dot = QLabel("●")
        dot.setStyleSheet("color: #89b4fa; font-size: 10px;")
        dot.setFixedWidth(16)

        self.title_label = QLabel("WallMusic")
        self.title_label.setObjectName("titleLabel")

        layout.addWidget(dot)
        layout.addSpacing(6)
        layout.addWidget(self.title_label)
        layout.addStretch()

        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setObjectName("settingsBtn")
        self.settings_btn.setFixedSize(28, 28)
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.setToolTip("设置")
        self.settings_btn.clicked.connect(self.settings_clicked.emit)

        self.min_btn = QPushButton()
        self.min_btn.setObjectName("winBtnMin")
        self.min_btn.setFixedSize(14, 14)
        self.min_btn.clicked.connect(self._on_minimize)
        self.min_btn.setToolTip("最小化")

        self.close_btn = QPushButton()
        self.close_btn.setObjectName("winBtnClose")
        self.close_btn.setFixedSize(14, 14)
        self.close_btn.clicked.connect(self._on_close)
        self.close_btn.setToolTip("关闭")

        layout.addWidget(self.settings_btn)
        layout.addSpacing(8)
        layout.addWidget(self.min_btn)
        layout.addSpacing(8)
        layout.addWidget(self.close_btn)
        layout.addSpacing(4)

    def _on_minimize(self):
        if self.parent_window:
            self.parent_window.showMinimized()

    def _on_close(self):
        if self.parent_window:
            self.parent_window.close()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.parent_window:
            self._mouse_pressed = True
            self._mouse_pos = event.globalPosition().toPoint() - self.parent_window.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._mouse_pressed and self.parent_window:
            self.parent_window.move(event.globalPosition().toPoint() - self._mouse_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._mouse_pressed = False
