"""壁纸控制面板 - [#16]倒计时显示"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap

from core.wallpaper_manager import WallpaperManager
from utils.formatting import format_countdown


class WallpaperWidget(QWidget):

    def __init__(self, wallpaper_manager: WallpaperManager, parent=None):
        super().__init__(parent)
        self.wallpaper_mgr = wallpaper_manager
        self.setObjectName("wallpaperWidget")
        self._setup_ui()
        self._connect_signals()
        self._update_auto_state(self.wallpaper_mgr.is_auto_change)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 4, 16, 4)

        card = QFrame()
        card.setObjectName("wallpaperCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(10)

        header = QHBoxLayout()
        icon_label = QLabel("🖼")
        icon_label.setStyleSheet("font-size: 18px;")
        title_label = QLabel("壁纸")
        title_label.setObjectName("cardTitle")
        header.addWidget(icon_label)
        header.addSpacing(4)
        header.addWidget(title_label)
        header.addStretch()

        self.auto_badge = QLabel("自动")
        self.auto_badge.setObjectName("autoBadge")
        self.auto_badge.setFixedHeight(20)
        header.addWidget(self.auto_badge)

        header.addSpacing(4)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #a6e3a1; font-size: 8px;")
        header.addWidget(self.status_dot)
        card_layout.addLayout(header)

        self.preview_label = QLabel()
        self.preview_label.setObjectName("wallpaperPreview")
        self.preview_label.setFixedHeight(110)
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setText("等待加载...")
        card_layout.addWidget(self.preview_label)

        bottom = QHBoxLayout()
        self.status_label = QLabel("")
        self.status_label.setObjectName("statusLabel")

        self.countdown_label = QLabel("")
        self.countdown_label.setObjectName("statusLabel")
        self.countdown_label.setStyleSheet("color: #585b70; font-size: 10px;")

        self.change_btn = QPushButton("换一张")
        self.change_btn.setObjectName("changeBtn")
        self.change_btn.setFixedHeight(30)
        self.change_btn.setFixedWidth(72)
        self.change_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        bottom.addWidget(self.status_label)
        bottom.addSpacing(8)
        bottom.addWidget(self.countdown_label)
        bottom.addStretch()
        bottom.addWidget(self.change_btn)
        card_layout.addLayout(bottom)

        layout.addWidget(card)

    def _connect_signals(self):
        self.change_btn.clicked.connect(self._on_change_clicked)
        self.wallpaper_mgr.wallpaper_changed.connect(self._on_wallpaper_changed)
        self.wallpaper_mgr.wallpaper_error.connect(self._on_wallpaper_error)
        self.wallpaper_mgr.auto_change_toggled.connect(self._update_auto_state)
        self.wallpaper_mgr.countdown_update.connect(self._on_countdown)

    def _update_auto_state(self, enabled: bool):
        if enabled:
            self.auto_badge.setText("⚡ 自动")
            self.auto_badge.setStyleSheet("""
                QLabel#autoBadge {
                    background-color: rgba(166, 227, 161, 0.15);
                    color: #a6e3a1;
                    border: 1px solid rgba(166, 227, 161, 0.3);
                    border-radius: 4px; padding: 2px 8px;
                    font-size: 10px; font-weight: bold;
                }
            """)
        else:
            self.auto_badge.setText("手动")
            self.auto_badge.setStyleSheet("""
                QLabel#autoBadge {
                    background-color: rgba(108, 112, 134, 0.15);
                    color: #6c7086;
                    border: 1px solid rgba(108, 112, 134, 0.3);
                    border-radius: 4px; padding: 2px 8px; font-size: 10px;
                }
            """)
            self.countdown_label.setText("")

    def _on_change_clicked(self):
        self.status_label.setText("正在获取...")
        self.status_label.setStyleSheet("color: #89b4fa; font-size: 10px;")
        self.status_dot.setStyleSheet("color: #89b4fa; font-size: 8px;")
        self.change_btn.setEnabled(False)
        self.wallpaper_mgr.change_now()

    def _on_wallpaper_changed(self, path: str):
        self.change_btn.setEnabled(True)
        self.status_label.setText("✅ 已更换")
        self.status_label.setStyleSheet("color: #a6e3a1; font-size: 10px;")
        self.status_dot.setStyleSheet("color: #a6e3a1; font-size: 8px;")
        try:
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    self.preview_label.width() - 8,
                    self.preview_label.height() - 8,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.preview_label.setPixmap(scaled)
        except Exception:
            pass

    def _on_wallpaper_error(self, error_msg: str):
        self.change_btn.setEnabled(True)
        self.status_label.setText("✗ 失败")
        self.status_label.setStyleSheet("color: #f38ba8; font-size: 10px;")
        self.status_dot.setStyleSheet("color: #f38ba8; font-size: 8px;")

    def _on_countdown(self, remaining: int):
        """[#16] 显示下次壁纸切换倒计时"""
        text = format_countdown(remaining)
        if text:
            self.countdown_label.setText(f"下次: {text}")
        else:
            self.countdown_label.setText("")
