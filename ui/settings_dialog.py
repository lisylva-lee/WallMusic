"""设置对话框 - WCAG AA 对比度合规"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QTabWidget, QWidget, QLabel, QLineEdit,
    QSpinBox, QComboBox, QPushButton, QMessageBox,
    QFrame, QCheckBox
)
from PyQt6.QtCore import Qt

from core.config_manager import ConfigManager
from utils.constants import (
    MUSIC_CATEGORIES, MUSIC_SOURCE_API, MUSIC_SOURCE_LOCAL, APP_VERSION,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_SECONDARY, COLOR_TEXT_TERTIARY,
    COLOR_TEXT_DIM, COLOR_BG_PRIMARY, COLOR_BG_CARD, COLOR_BG_INPUT,
    COLOR_BORDER, COLOR_ACCENT_BLUE, COLOR_ACCENT_GREEN, COLOR_ACCENT_YELLOW,
)
from utils.autostart import AutoStartManager
from utils.logger import logger


class ToggleSwitch(QCheckBox):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setObjectName("toggleSwitch")
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class SettingsDialog(QDialog):
    """设置对话框 — 全面 WCAG AA 对比度合规"""

    def __init__(self, config_manager: ConfigManager, music_manager=None, parent=None):
        super().__init__(parent)
        self.config = config_manager
        self.music_manager = music_manager
        self.setWindowTitle("设置")
        self.setFixedSize(460, 580)
        self.setObjectName("settingsDialog")
        self.setStyleSheet(self._build_style())
        self._setup_ui()
        self._load_values()

    def _build_style(self) -> str:
        return f"""
        QDialog#settingsDialog {{
            background-color: {COLOR_BG_PRIMARY};
            border: 1px solid #313244;
        }}

        QDialog#settingsDialog QLabel {{
            color: {COLOR_TEXT_SECONDARY};
            font-size: 12px;
        }}
        QLabel#settingsTitle {{
            color: #ffffff;
            font-size: 16px;
            font-weight: bold;
        }}
        QLabel#formLabel {{
            color: {COLOR_TEXT_PRIMARY};
            font-size: 13px;
            font-weight: bold;
        }}
        QLabel#hintLabel {{
            color: {COLOR_TEXT_TERTIARY};
            font-size: 10px;
        }}
        QLabel#versionLabel {{
            color: {COLOR_TEXT_DIM};
            font-size: 10px;
        }}
        QLabel#dbInfoLabel {{
            color: {COLOR_ACCENT_GREEN};
            font-size: 11px;
            font-weight: bold;
        }}

        QTabWidget#settingsTabs::pane {{
            background-color: {COLOR_BG_CARD};
            border: 1px solid #2e2e42;
            border-radius: 10px;
            top: -1px;
        }}
        QTabWidget#settingsTabs QTabBar::tab {{
            background-color: {COLOR_BG_PRIMARY};
            color: {COLOR_TEXT_TERTIARY};
            border: none;
            padding: 8px 16px;
            margin-right: 2px;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
            font-size: 12px;
            font-weight: bold;
        }}
        QTabWidget#settingsTabs QTabBar::tab:selected {{
            background-color: {COLOR_BG_CARD};
            color: #ffffff;
        }}
        QTabWidget#settingsTabs QTabBar::tab:hover {{
            color: {COLOR_TEXT_PRIMARY};
        }}

        QLineEdit {{
            background-color: {COLOR_BG_INPUT};
            color: #ffffff;
            border: 1px solid {COLOR_BORDER};
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 12px;
            selection-background-color: #45475a;
            selection-color: #ffffff;
        }}
        QLineEdit:focus {{
            border-color: {COLOR_ACCENT_BLUE};
        }}
        QLineEdit::placeholder {{
            color: {COLOR_TEXT_DIM};
        }}

        QSpinBox {{
            background-color: {COLOR_BG_INPUT};
            color: #ffffff;
            border: 1px solid {COLOR_BORDER};
            border-radius: 8px;
            padding: 4px 8px;
            font-size: 12px;
        }}
        QSpinBox::up-button, QSpinBox::down-button {{
            background-color: #363649;
            border: none; width: 20px;
        }}
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
            background-color: #45475a;
        }}
        QSpinBox::up-arrow {{
            image: none; width: 0; height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-bottom: 5px solid {COLOR_TEXT_PRIMARY};
        }}
        QSpinBox::down-arrow {{
            image: none; width: 0; height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 5px solid {COLOR_TEXT_PRIMARY};
        }}

        QComboBox {{
            background-color: {COLOR_BG_INPUT};
            color: #ffffff;
            border: 1px solid {COLOR_BORDER};
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 12px;
        }}
        QComboBox::drop-down {{ border: none; width: 28px; }}
        QComboBox::down-arrow {{
            image: none; width: 0; height: 0;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid {COLOR_TEXT_PRIMARY};
        }}
        QComboBox QAbstractItemView {{
            background-color: {COLOR_BG_CARD};
            color: #ffffff;
            border: 1px solid {COLOR_BORDER};
            selection-background-color: #363649;
            selection-color: #ffffff;
            border-radius: 6px;
            padding: 4px;
            outline: none;
        }}
        QComboBox QAbstractItemView::item {{
            padding: 6px 10px;
            color: {COLOR_TEXT_SECONDARY};
        }}
        QComboBox QAbstractItemView::item:selected {{
            background-color: #363649;
            color: #ffffff;
        }}

        QCheckBox#toggleSwitch {{
            color: {COLOR_TEXT_PRIMARY};
            font-size: 13px;
            font-weight: bold;
            spacing: 12px;
        }}
        QCheckBox#toggleSwitch::indicator {{
            width: 42px; height: 24px; border-radius: 12px;
            background-color: #45475a;
            border: 2px solid #585b70;
        }}
        QCheckBox#toggleSwitch::indicator:checked {{
            background-color: {COLOR_ACCENT_BLUE};
            border-color: #74c7ec;
        }}
        QCheckBox#toggleSwitch::indicator:hover {{
            border-color: {COLOR_TEXT_DIM};
        }}
        QCheckBox#toggleSwitch::indicator:checked:hover {{
            background-color: #74c7ec;
            border-color: {COLOR_ACCENT_BLUE};
        }}

        QPushButton#saveBtn {{
            background-color: {COLOR_ACCENT_BLUE};
            color: {COLOR_BG_PRIMARY};
            border: none; border-radius: 8px;
            font-weight: bold; font-size: 13px;
        }}
        QPushButton#saveBtn:hover {{ background-color: #74c7ec; }}
        QPushButton#saveBtn:pressed {{ background-color: #b4befe; }}

        QPushButton#cancelBtn {{
            background-color: #363649;
            color: {COLOR_TEXT_SECONDARY};
            border: 1px solid #45475a;
            border-radius: 8px; font-size: 12px;
        }}
        QPushButton#cancelBtn:hover {{
            background-color: #45475a; color: #ffffff;
        }}

        QPushButton#resetBtn {{
            background-color: transparent;
            color: {COLOR_ACCENT_YELLOW};
            border: 1px solid {COLOR_ACCENT_YELLOW};
            border-radius: 8px; font-size: 11px;
        }}
        QPushButton#resetBtn:hover {{
            background-color: {COLOR_ACCENT_YELLOW};
            color: {COLOR_BG_PRIMARY};
        }}

        QFrame#separator {{
            background-color: {COLOR_BORDER};
            max-height: 1px;
        }}

        QScrollBar:vertical {{
            background: transparent; width: 6px;
        }}
        QScrollBar::handle:vertical {{
            background: #45475a; border-radius: 3px; min-height: 20px;
        }}
        """

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        title = QLabel("⚙ 设置")
        title.setObjectName("settingsTitle")
        layout.addWidget(title)

        line = QFrame()
        line.setObjectName("separator")
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("settingsTabs")
        self.tabs.setDocumentMode(True)

        self._setup_wallpaper_tab()
        self._setup_music_tab()
        self._setup_general_tab()

        layout.addWidget(self.tabs)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        self.reset_btn = QPushButton("恢复默认")
        self.reset_btn.setObjectName("resetBtn")
        self.reset_btn.setFixedSize(86, 36)
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.clicked.connect(self._on_reset)

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("cancelBtn")
        self.cancel_btn.setFixedSize(72, 36)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("保 存")
        self.save_btn.setObjectName("saveBtn")
        self.save_btn.setFixedSize(72, 36)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(self.reset_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        layout.addLayout(btn_row)

    def _setup_wallpaper_tab(self):
        tab = QWidget()
        ly = QVBoxLayout(tab)
        ly.setSpacing(14)
        ly.setContentsMargins(16, 20, 16, 12)
        ly.addWidget(self._form_label("API 地址"))
        self.w_api = QLineEdit()
        self.w_api.setPlaceholderText("输入壁纸 API 地址...")
        self.w_api.setMinimumHeight(36)
        ly.addWidget(self.w_api)
        ly.addWidget(self._form_label("自动更换间隔"))
        self.w_interval = QSpinBox()
        self.w_interval.setRange(1, 1440)
        self.w_interval.setSuffix("  分钟")
        self.w_interval.setMinimumHeight(36)
        ly.addWidget(self.w_interval)
        ly.addSpacing(4)
        self.w_auto_change = ToggleSwitch("启用自动更换壁纸")
        ly.addWidget(self.w_auto_change)
        h = QLabel("关闭后壁纸不会自动更换，但仍可手动点击「换一张」")
        h.setObjectName("hintLabel")
        h.setWordWrap(True)
        ly.addWidget(h)
        ly.addStretch()
        dh = QLabel("默认 API: https://www.loliapi.com/acg/")
        dh.setObjectName("hintLabel")
        ly.addWidget(dh)
        self.tabs.addTab(tab, "  🖼 壁纸  ")

    def _setup_music_tab(self):
        tab = QWidget()
        ly = QVBoxLayout(tab)
        ly.setSpacing(12)
        ly.setContentsMargins(16, 20, 16, 12)
        ly.addWidget(self._form_label("音乐来源"))
        self.m_source = QComboBox()
        self.m_source.addItem("🌐 在线 API", MUSIC_SOURCE_API)
        self.m_source.addItem("💾 本地曲库", MUSIC_SOURCE_LOCAL)
        self.m_source.setMinimumHeight(36)
        self.m_source.currentIndexChanged.connect(self._on_source_changed)
        ly.addWidget(self.m_source)
        ly.addWidget(self._separator())

        self.api_section = QWidget()
        al = QVBoxLayout(self.api_section)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(10)
        al.addWidget(self._form_label("API 地址"))
        self.m_api = QLineEdit()
        self.m_api.setPlaceholderText("输入音乐 API 地址...")
        self.m_api.setMinimumHeight(36)
        al.addWidget(self.m_api)
        al.addWidget(self._form_label("歌曲分类"))
        self.m_category = QComboBox()
        self.m_category.addItems(MUSIC_CATEGORIES)
        self.m_category.setMinimumHeight(36)
        al.addWidget(self.m_category)
        ly.addWidget(self.api_section)

        self.local_section = QWidget()
        ll = QVBoxLayout(self.local_section)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(8)
        ll.addWidget(self._form_label("数据库文件"))
        self.m_db_path = QLineEdit()
        self.m_db_path.setPlaceholderText("music.db")
        self.m_db_path.setMinimumHeight(36)
        self.m_db_path.setReadOnly(True)
        ll.addWidget(self.m_db_path)
        self.db_info = QLabel("曲库: 0 首歌曲")
        self.db_info.setObjectName("dbInfoLabel")
        ll.addWidget(self.db_info)
        ly.addWidget(self.local_section)
        self.local_section.hide()

        ly.addWidget(self._separator())
        self.m_auto_play = ToggleSwitch("启动时自动播放音乐")
        ly.addWidget(self.m_auto_play)
        h = QLabel("开启后每次启动会自动获取随机歌曲并播放")
        h.setObjectName("hintLabel")
        h.setWordWrap(True)
        ly.addWidget(h)
        ly.addStretch()
        dh = QLabel("默认 API: https://api.suyanw.cn/api/wyrp.php")
        dh.setObjectName("hintLabel")
        ly.addWidget(dh)
        self.tabs.addTab(tab, "  🎵 音乐  ")

    def _setup_general_tab(self):
        tab = QWidget()
        ly = QVBoxLayout(tab)
        ly.setSpacing(14)
        ly.setContentsMargins(16, 24, 16, 12)
        ly.addWidget(self._form_label("启动"))
        self.g_autostart = ToggleSwitch("开机自动启动")
        ly.addWidget(self.g_autostart)
        h = QLabel("设置 Windows 登录时自动运行本程序")
        h.setObjectName("hintLabel")
        ly.addWidget(h)
        ly.addWidget(self._separator())
        ly.addWidget(self._form_label("窗口行为"))
        self.g_tray = ToggleSwitch("关闭窗口时最小化到托盘")
        self.g_tray.setChecked(True)
        ly.addWidget(self.g_tray)
        th = QLabel("关闭后点击 ✕ 将直接退出程序")
        th.setObjectName("hintLabel")
        ly.addWidget(th)
        ly.addStretch()
        ver = QLabel(f"WallMusic v{APP_VERSION}")
        ver.setObjectName("versionLabel")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ly.addWidget(ver)
        self.tabs.addTab(tab, "  ⚙ 通用  ")

    @staticmethod
    def _form_label(text: str) -> QLabel:
        lb = QLabel(text)
        lb.setObjectName("formLabel")
        return lb

    @staticmethod
    def _separator() -> QFrame:
        s = QFrame()
        s.setObjectName("separator")
        s.setFrameShape(QFrame.Shape.HLine)
        return s

    def _on_source_changed(self, _index):
        if self.m_source.currentData() == MUSIC_SOURCE_LOCAL:
            self.api_section.hide()
            self.local_section.show()
            self._update_db_info()
        else:
            self.api_section.show()
            self.local_section.hide()

    def _update_db_info(self):
        if self.music_manager:
            self.db_info.setText(f"曲库: {self.music_manager.local_db.song_count} 首歌曲")

    def _load_values(self):
        self.w_api.setText(self.config.get("wallpaper.api_url", ""))
        self.w_interval.setValue(self.config.get("wallpaper.interval_minutes", 30))
        self.w_auto_change.setChecked(self.config.get("wallpaper.auto_change", True))

        source = self.config.get("music.source", MUSIC_SOURCE_API)
        idx = self.m_source.findData(source)
        if idx >= 0:
            self.m_source.setCurrentIndex(idx)
        self._on_source_changed(idx)

        self.m_api.setText(self.config.get("music.api_url", ""))
        cat = self.config.get("music.category", "榜单随机歌曲")
        ci = self.m_category.findText(cat)
        if ci >= 0:
            self.m_category.setCurrentIndex(ci)
        self.m_auto_play.setChecked(self.config.get("music.auto_play", False))
        self.m_db_path.setText(self.config.get("music.local_db_path", "music.db"))
        self._update_db_info()
        self.g_autostart.setChecked(AutoStartManager.is_enabled())
        self.g_tray.setChecked(self.config.get("app.minimize_to_tray", True))

    def _on_save(self):
        w_api = self.w_api.text().strip()
        m_api = self.m_api.text().strip()
        source = self.m_source.currentData()

        if not w_api:
            QMessageBox.warning(self, "提示", "壁纸 API 地址不能为空")
            return
        if source == MUSIC_SOURCE_API and not m_api:
            QMessageBox.warning(self, "提示", "音乐 API 地址不能为空")
            return

        self.config.set_many({
            "wallpaper.api_url": w_api,
            "wallpaper.interval_minutes": self.w_interval.value(),
            "wallpaper.auto_change": self.w_auto_change.isChecked(),
            "music.source": source,
            "music.api_url": m_api,
            "music.category": self.m_category.currentText(),
            "music.auto_play": self.m_auto_play.isChecked(),
            "app.minimize_to_tray": self.g_tray.isChecked(),
        })

        if self.music_manager and source != self.music_manager.music_source:
            self.music_manager.set_music_source(source)

        autostart_desired = self.g_autostart.isChecked()
        if autostart_desired != AutoStartManager.is_enabled():
            if not AutoStartManager.set_enabled(autostart_desired):
                QMessageBox.warning(self, "提示", "设置开机启动失败")
                return
        self.config.set("app.auto_start", autostart_desired)

        logger.info("设置已保存")
        self.accept()

    def _on_reset(self):
        r = QMessageBox.question(self, "确认", "恢复所有默认设置？",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Yes:
            self.config.reset()
            AutoStartManager.disable()
            self._load_values()
