"""主窗口 - 含自定义窗口图标"""

import os
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QApplication,
    QSystemTrayIcon, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QBrush, QIcon

from core.config_manager import ConfigManager
from core.api_client import APIClient
from core.wallpaper_manager import WallpaperManager
from core.music_manager import MusicManager

from ui.title_bar import TitleBar
from ui.wallpaper_widget import WallpaperWidget
from ui.music_widget import MusicWidget
from ui.tray_icon import TrayIcon
from ui.settings_dialog import SettingsDialog

from utils.constants import WINDOW_WIDTH, WINDOW_HEIGHT, APP_NAME
from utils.logger import logger


class MainContent(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mainContent")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 16, 16)
        painter.fillPath(path, QBrush(QColor("#1e1e2e")))
        painter.setPen(QColor("#2a2a3c"))
        painter.drawPath(path)


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()

        self.config_mgr = ConfigManager()
        self.api_client = APIClient()
        self.wallpaper_mgr = WallpaperManager(self.config_mgr, self.api_client)
        self.music_mgr = MusicManager(self.config_mgr, self.api_client)

        self.setWindowTitle(APP_NAME)
        self.setFixedSize(WINDOW_WIDTH + 20, WINDOW_HEIGHT + 20)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._set_window_icon()

        self._setup_ui()
        self._setup_tray()
        self._connect_signals()
        self._apply_styles()

        QTimer.singleShot(500, self._start_services)
        logger.info("主窗口就绪")

    def _set_window_icon(self):
        """
        设置窗口图标 - 任务栏显示
        优先查找顺序：app.ico → app.png
        """
        icon_candidates = [
            os.path.join("resources", "icons", "app.ico"),
            os.path.join("resources", "icons", "app.png"),
        ]

        for path in icon_candidates:
            if os.path.exists(path):
                icon = QIcon(path)
                if not icon.isNull():
                    self.setWindowIcon(icon)
                    logger.info(f"窗口图标加载成功: {path}")
                    return

        logger.warning("未找到窗口图标文件")

    def _setup_ui(self):
        outer = QWidget()
        outer.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCentralWidget(outer)

        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(10, 10, 10, 10)

        self.content = MainContent()

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 80))
        shadow.setOffset(0, 4)
        self.content.setGraphicsEffect(shadow)

        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 8)
        content_layout.setSpacing(0)

        self.title_bar = TitleBar(self)
        self.wallpaper_widget = WallpaperWidget(self.wallpaper_mgr)
        self.music_widget = MusicWidget(self.music_mgr)

        content_layout.addWidget(self.title_bar)
        content_layout.addWidget(self.wallpaper_widget)
        content_layout.addWidget(self.music_widget)
        content_layout.addStretch()

        outer_layout.addWidget(self.content)

    def _setup_tray(self):
        self.tray_icon = TrayIcon(self)
        self.tray_icon.show()

    def _connect_signals(self):
        self.title_bar.settings_clicked.connect(self.on_open_settings)
        self.music_mgr.state_changed.connect(self.tray_icon.update_play_state)
        self.music_mgr.song_changed.connect(self._update_tray_song)

    def _start_services(self):
        self.wallpaper_mgr.start()
        self.music_mgr.start_auto_play_if_enabled()

    def _update_tray_song(self, info: dict):
        self.tray_icon.update_song_tooltip(
            info.get("name", "未知"),
            info.get("nickname", "未知")
        )

    def _apply_styles(self):
        qss_path = os.path.join("resources", "styles", "dark_theme.qss")
        if os.path.exists(qss_path):
            with open(qss_path, 'r', encoding='utf-8') as f:
                self.setStyleSheet(f.read())
        else:
            self.setStyleSheet(self._builtin_style())

    def _builtin_style(self) -> str:
        return """
        * {
            font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
        }

        QWidget#titleBar { background: transparent; }

        QLabel#titleLabel {
            color: #cdd6f4; font-size: 13px; font-weight: bold;
        }

        QPushButton#settingsBtn {
            background-color: transparent; color: #6c7086;
            border: none; border-radius: 14px; font-size: 15px;
        }
        QPushButton#settingsBtn:hover {
            background-color: #313244; color: #cdd6f4;
        }

        QPushButton#winBtnMin {
            background-color: #f9e2af; border: none; border-radius: 7px;
        }
        QPushButton#winBtnMin:hover { background-color: #fab387; }

        QPushButton#winBtnClose {
            background-color: #f38ba8; border: none; border-radius: 7px;
        }
        QPushButton#winBtnClose:hover { background-color: #eba0ac; }

        QFrame#wallpaperCard, QFrame#musicCard {
            background-color: #252536; border-radius: 14px;
            border: 1px solid #2e2e42;
        }

        QLabel#cardTitle {
            color: #cdd6f4; font-size: 13px; font-weight: bold;
        }

        QLabel#wallpaperPreview {
            background-color: #1e1e2e; border-radius: 10px;
            color: #585b70; font-size: 11px;
        }

        QLabel#songName {
            color: #cdd6f4; font-size: 15px; font-weight: bold;
        }
        QLabel#artistName { color: #a6adc8; font-size: 11px; }
        QLabel#comment { color: #6c7086; font-size: 10px; font-style: italic; }
        QLabel#timeLabel { color: #585b70; font-size: 10px; }
        QLabel#volValue { color: #585b70; font-size: 10px; }
        QLabel#statusLabel, QLabel#musicStatus { font-size: 10px; color: #585b70; }

        QPushButton#changeBtn {
            background-color: #363649; color: #a6e3a1;
            border: 1px solid #3e3e55; border-radius: 8px;
            font-size: 11px; font-weight: bold; padding: 4px 10px;
        }
        QPushButton#changeBtn:hover {
            background-color: #3e3e55; border-color: #a6e3a1;
        }
        QPushButton#changeBtn:pressed {
            background-color: #a6e3a1; color: #1e1e2e;
        }
        QPushButton#changeBtn:disabled {
            background-color: #2a2a3c; color: #45475a; border-color: #2a2a3c;
        }

        QPushButton#playBtn {
            background-color: #89b4fa; color: #1e1e2e;
            border: none; border-radius: 30px;
        }
        QPushButton#playBtn:hover { background-color: #74c7ec; }
        QPushButton#playBtn:pressed { background-color: #b4befe; }
        QPushButton#playBtn:disabled { background-color: #363649; }

        QPushButton#nextBtn {
            background-color: #363649; color: #bac2de;
            border: 1px solid #3e3e55; border-radius: 22px;
        }
        QPushButton#nextBtn:hover {
            background-color: #3e3e55; border-color: #89b4fa;
        }
        QPushButton#nextBtn:disabled {
            background-color: #2a2a3c; border-color: #2a2a3c;
        }

        QSlider#progressSlider::groove:horizontal {
            background: #313244; height: 3px; border-radius: 1px;
        }
        QSlider#progressSlider::handle:horizontal {
            background: #89b4fa; width: 10px; height: 10px;
            margin: -4px 0; border-radius: 5px;
        }
        QSlider#progressSlider::handle:horizontal:hover {
            background: #74c7ec; width: 12px; height: 12px;
            margin: -5px 0; border-radius: 6px;
        }
        QSlider#progressSlider::sub-page:horizontal {
            background: #89b4fa; border-radius: 1px;
        }

        QSlider#volumeSlider::groove:horizontal {
            background: #313244; height: 3px; border-radius: 1px;
        }
        QSlider#volumeSlider::handle:horizontal {
            background: #a6e3a1; width: 10px; height: 10px;
            margin: -4px 0; border-radius: 5px;
        }
        QSlider#volumeSlider::sub-page:horizontal {
            background: #a6e3a1; border-radius: 1px;
        }

        QDialog#settingsDialog { background-color: #1e1e2e; border: 1px solid #313244; }
        QLabel#settingsTitle { color: #cdd6f4; }

        QTabWidget#settingsTabs::pane {
            background-color: #252536; border: 1px solid #2e2e42;
            border-radius: 10px; top: -1px;
        }
        QTabWidget#settingsTabs QTabBar::tab {
            background-color: #1e1e2e; color: #6c7086; border: none;
            padding: 8px 16px; margin-right: 2px;
            border-top-left-radius: 8px; border-top-right-radius: 8px; font-size: 12px;
        }
        QTabWidget#settingsTabs QTabBar::tab:selected {
            background-color: #252536; color: #cdd6f4;
        }
        QTabWidget#settingsTabs QTabBar::tab:hover { color: #bac2de; }

        QLineEdit {
            background-color: #1e1e2e; color: #cdd6f4;
            border: 1px solid #3e3e55; border-radius: 8px;
            padding: 6px 10px; font-size: 12px; selection-background-color: #45475a;
        }
        QLineEdit:focus { border-color: #89b4fa; }

        QSpinBox {
            background-color: #1e1e2e; color: #cdd6f4;
            border: 1px solid #3e3e55; border-radius: 8px;
            padding: 4px 8px; font-size: 12px;
        }

        QComboBox {
            background-color: #1e1e2e; color: #cdd6f4;
            border: 1px solid #3e3e55; border-radius: 8px;
            padding: 6px 10px; font-size: 12px;
        }
        QComboBox::drop-down { border: none; width: 28px; }
        QComboBox QAbstractItemView {
            background-color: #252536; color: #cdd6f4;
            border: 1px solid #3e3e55; selection-background-color: #363649;
            border-radius: 6px; padding: 4px;
        }

        QCheckBox#toggleSwitch {
            color: #cdd6f4; font-size: 12px; spacing: 10px;
        }
        QCheckBox#toggleSwitch::indicator {
            width: 40px; height: 22px; border-radius: 11px;
            background-color: #45475a; border: none;
        }
        QCheckBox#toggleSwitch::indicator:checked { background-color: #89b4fa; }
        QCheckBox#toggleSwitch::indicator:hover { background-color: #585b70; }
        QCheckBox#toggleSwitch::indicator:checked:hover { background-color: #74c7ec; }

        QPushButton#saveBtn {
            background-color: #89b4fa; color: #1e1e2e;
            border: none; border-radius: 8px; font-weight: bold; font-size: 12px;
        }
        QPushButton#saveBtn:hover { background-color: #74c7ec; }

        QPushButton#cancelBtn {
            background-color: #363649; color: #bac2de;
            border: 1px solid #3e3e55; border-radius: 8px; font-size: 12px;
        }
        QPushButton#cancelBtn:hover { background-color: #45475a; }

        QPushButton#resetBtn {
            background-color: transparent; color: #f9e2af;
            border: 1px solid #f9e2af; border-radius: 8px; font-size: 11px;
        }
        QPushButton#resetBtn:hover { background-color: #f9e2af; color: #1e1e2e; }

        QToolTip {
            background-color: #313244; color: #cdd6f4;
            border: 1px solid #45475a; border-radius: 6px;
            padding: 4px 8px; font-size: 11px;
        }
        """

    def on_change_wallpaper(self):
        self.wallpaper_mgr.change_now()

    def on_play_pause(self):
        self.music_mgr.toggle_play_pause()

    def on_next_song(self):
        self.music_mgr.next_song()

    def on_open_settings(self):
        old_auto_change = self.config_mgr.get("wallpaper.auto_change", True)
        old_interval = self.config_mgr.get("wallpaper.interval_minutes", 30)

        dialog = SettingsDialog(self.config_mgr, self.music_mgr, self)
        if dialog.exec():
            new_auto_change = self.config_mgr.get("wallpaper.auto_change", True)
            new_interval = self.config_mgr.get("wallpaper.interval_minutes", 30)

            if new_auto_change != old_auto_change:
                self.wallpaper_mgr.set_auto_change(new_auto_change)
            if new_interval != old_interval and new_auto_change:
                self.wallpaper_mgr.update_interval(new_interval)

            logger.info("设置已保存并应用")

    def cleanup(self):
        """清理所有资源"""
        logger.info("清理资源...")
        try:
            self.wallpaper_mgr.stop()
        except Exception as e:
            logger.error(f"壁纸管理器清理异常: {e}")

        try:
            self.music_mgr.cleanup()
        except Exception as e:
            logger.error(f"音乐管理器清理异常: {e}")

        try:
            self.api_client.close()
        except Exception as e:
            logger.error(f"API客户端关闭异常: {e}")

        try:
            self.config_mgr.flush()
        except Exception as e:
            logger.error(f"配置写盘异常: {e}")

        logger.info("资源清理完成")

    def closeEvent(self, event):
        if self.config_mgr.get("app.minimize_to_tray", True):
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(
                APP_NAME, "已最小化到托盘",
                QSystemTrayIcon.MessageIcon.Information, 1500
            )
        else:
            self.cleanup()
            event.accept()
