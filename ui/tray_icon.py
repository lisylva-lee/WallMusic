"""系统托盘图标 - 使用自定义图标文件"""

import os
from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import Qt

from utils.constants import APP_NAME
from utils.logger import logger


class TrayIcon(QSystemTrayIcon):
    """系统托盘图标"""

    def __init__(self, main_window, parent=None):
        icon = self._load_icon()
        super().__init__(icon, parent)

        self.main_window = main_window
        self._setup_menu()
        self._connect_signals()
        self.setToolTip(f"{APP_NAME} - 壁纸 & 音乐播放器")

    def _load_icon(self) -> QIcon:
        """
        按优先级加载图标：
        1. resources/icons/tray.png
        2. resources/icons/app.png
        3. resources/icons/tray.ico
        4. resources/icons/app.ico
        5. 内置绘制的默认图标
        """
        icon_candidates = [
            os.path.join("resources", "icons", "tray.png"),
            os.path.join("resources", "icons", "app.png"),
            os.path.join("resources", "icons", "tray.ico"),
            os.path.join("resources", "icons", "app.ico"),
        ]

        for path in icon_candidates:
            if os.path.exists(path):
                icon = QIcon(path)
                if not icon.isNull():
                    logger.info(f"托盘图标加载成功: {path}")
                    return icon

        logger.warning("未找到自定义图标，使用内置默认图标")
        return self._create_default_icon()

    def _create_default_icon(self) -> QIcon:
        """内置默认图标（备用）"""
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor("#89b4fa"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(2, 2, 28, 28)
        painter.setPen(QColor("#1e1e2e"))
        font = QFont()
        font.setPointSize(14)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "♪")
        painter.end()
        return QIcon(pixmap)

    def _setup_menu(self):
        menu = QMenu()
        self.action_show = menu.addAction("📱 显示主窗口")
        menu.addSeparator()
        self.action_change_wallpaper = menu.addAction("🖼 立即更换壁纸")
        menu.addSeparator()
        self.action_play_pause = menu.addAction("▶ 播放")
        self.action_next = menu.addAction("⏭ 下一首")
        menu.addSeparator()
        self.action_settings = menu.addAction("⚙ 设置")
        menu.addSeparator()
        self.action_exit = menu.addAction("❌ 退出")
        self.setContextMenu(menu)

    def _connect_signals(self):
        self.action_show.triggered.connect(self._show_window)
        self.action_change_wallpaper.triggered.connect(
            self.main_window.on_change_wallpaper
        )
        self.action_play_pause.triggered.connect(
            self.main_window.on_play_pause
        )
        self.action_next.triggered.connect(
            self.main_window.on_next_song
        )
        self.action_settings.triggered.connect(
            self.main_window.on_open_settings
        )
        self.action_exit.triggered.connect(self._on_exit)
        self.activated.connect(self._on_activated)

    def _show_window(self):
        self.main_window.show()
        self.main_window.activateWindow()
        self.main_window.raise_()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def _on_exit(self):
        self.main_window.cleanup()
        QApplication.quit()

    def update_play_state(self, state: str):
        if state == "playing":
            self.action_play_pause.setText("⏸ 暂停")
        else:
            self.action_play_pause.setText("▶ 播放")

    def update_song_tooltip(self, song_name: str, artist: str):
        self.setToolTip(f"{APP_NAME}\n🎵 {song_name} - {artist}")
