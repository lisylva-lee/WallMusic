"""设置对话框 - 高对比度文字 + 音乐源切换"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QTabWidget, QWidget, QLabel, QLineEdit,
    QSpinBox, QComboBox, QPushButton, QMessageBox,
    QFrame, QCheckBox
)
from PyQt6.QtCore import Qt

from core.config_manager import ConfigManager
from utils.constants import MUSIC_CATEGORIES, MUSIC_SOURCES, MUSIC_SOURCE_API, MUSIC_SOURCE_LOCAL
from utils.autostart import AutoStartManager
from utils.logger import logger


class ToggleSwitch(QCheckBox):
    """开关样式 CheckBox"""
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setObjectName("toggleSwitch")
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class SettingsDialog(QDialog):
    """设置对话框 - 高可读性 + 双音乐源"""

    def __init__(self, config_manager: ConfigManager, music_manager=None, parent=None):
        super().__init__(parent)
        self.config = config_manager
        self.music_manager = music_manager
        self.setWindowTitle("设置")
        self.setFixedSize(460, 580)
        self.setObjectName("settingsDialog")
        self.setStyleSheet(self._dialog_style())
        self._setup_ui()
        self._load_values()

    def _dialog_style(self) -> str:
        return """
        QDialog#settingsDialog {
            background-color: #1e1e2e;
            border: 1px solid #313244;
        }

        QDialog#settingsDialog QLabel {
            color: #e0e4f0;
            font-size: 12px;
        }

        QLabel#settingsTitle {
            color: #ffffff;
            font-size: 16px;
            font-weight: bold;
        }

        QLabel#formLabel {
            color: #e0e4f0;
            font-size: 13px;
            font-weight: bold;
        }

        QLabel#hintLabel {
            color: #9399b2;
            font-size: 10px;
        }

        QLabel#versionLabel {
            color: #6c7086;
            font-size: 10px;
        }

        QLabel#dbInfoLabel {
            color: #a6e3a1;
            font-size: 11px;
        }

        QTabWidget#settingsTabs::pane {
            background-color: #252536;
            border: 1px solid #2e2e42;
            border-radius: 10px;
            top: -1px;
        }

        QTabWidget#settingsTabs QTabBar::tab {
            background-color: #1e1e2e;
            color: #9399b2;
            border: none;
            padding: 8px 16px;
            margin-right: 2px;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
            font-size: 12px;
            font-weight: bold;
        }
        QTabWidget#settingsTabs QTabBar::tab:selected {
            background-color: #252536;
            color: #ffffff;
        }
        QTabWidget#settingsTabs QTabBar::tab:hover {
            color: #cdd6f4;
        }

        QLineEdit {
            background-color: #1a1a2e;
            color: #ffffff;
            border: 1px solid #3e3e55;
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 12px;
            selection-background-color: #45475a;
            selection-color: #ffffff;
        }
        QLineEdit:focus {
            border-color: #89b4fa;
        }
        QLineEdit::placeholder {
            color: #6c7086;
        }

        QSpinBox {
            background-color: #1a1a2e;
            color: #ffffff;
            border: 1px solid #3e3e55;
            border-radius: 8px;
            padding: 4px 8px;
            font-size: 12px;
        }
        QSpinBox::up-button, QSpinBox::down-button {
            background-color: #363649;
            border: none;
            width: 20px;
        }
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {
            background-color: #45475a;
        }
        QSpinBox::up-arrow {
            image: none;
            width: 0; height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-bottom: 5px solid #cdd6f4;
        }
        QSpinBox::down-arrow {
            image: none;
            width: 0; height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 5px solid #cdd6f4;
        }

        QComboBox {
            background-color: #1a1a2e;
            color: #ffffff;
            border: 1px solid #3e3e55;
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 12px;
        }
        QComboBox::drop-down {
            border: none;
            width: 28px;
        }
        QComboBox::down-arrow {
            image: none;
            width: 0; height: 0;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid #cdd6f4;
        }
        QComboBox QAbstractItemView {
            background-color: #252536;
            color: #ffffff;
            border: 1px solid #3e3e55;
            selection-background-color: #363649;
            selection-color: #ffffff;
            border-radius: 6px;
            padding: 4px;
            outline: none;
        }
        QComboBox QAbstractItemView::item {
            padding: 6px 10px;
            color: #e0e4f0;
        }
        QComboBox QAbstractItemView::item:selected {
            background-color: #363649;
            color: #ffffff;
        }

        QCheckBox#toggleSwitch {
            color: #e0e4f0;
            font-size: 13px;
            font-weight: bold;
            spacing: 12px;
        }
        QCheckBox#toggleSwitch::indicator {
            width: 42px;
            height: 24px;
            border-radius: 12px;
            background-color: #45475a;
            border: 2px solid #585b70;
        }
        QCheckBox#toggleSwitch::indicator:checked {
            background-color: #89b4fa;
            border-color: #74c7ec;
        }
        QCheckBox#toggleSwitch::indicator:hover {
            border-color: #6c7086;
        }
        QCheckBox#toggleSwitch::indicator:checked:hover {
            background-color: #74c7ec;
            border-color: #89b4fa;
        }

        QPushButton#saveBtn {
            background-color: #89b4fa;
            color: #1e1e2e;
            border: none;
            border-radius: 8px;
            font-weight: bold;
            font-size: 13px;
        }
        QPushButton#saveBtn:hover { background-color: #74c7ec; }
        QPushButton#saveBtn:pressed { background-color: #b4befe; }

        QPushButton#cancelBtn {
            background-color: #363649;
            color: #e0e4f0;
            border: 1px solid #45475a;
            border-radius: 8px;
            font-size: 12px;
        }
        QPushButton#cancelBtn:hover {
            background-color: #45475a;
            color: #ffffff;
        }

        QPushButton#resetBtn {
            background-color: transparent;
            color: #f9e2af;
            border: 1px solid #f9e2af;
            border-radius: 8px;
            font-size: 11px;
        }
        QPushButton#resetBtn:hover {
            background-color: #f9e2af;
            color: #1e1e2e;
        }

        QFrame#separator {
            background-color: #3e3e55;
            max-height: 1px;
        }

        QScrollBar:vertical {
            background: transparent; width: 6px;
        }
        QScrollBar::handle:vertical {
            background: #45475a; border-radius: 3px; min-height: 20px;
        }
        """

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        title = QLabel("⚙  设置")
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

        self.save_btn = QPushButton("保  存")
        self.save_btn.setObjectName("saveBtn")
        self.save_btn.setFixedSize(72, 36)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(self.reset_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        layout.addLayout(btn_row)

    def _setup_wallpaper_tab(self):
        w_tab = QWidget()
        w_layout = QVBoxLayout(w_tab)
        w_layout.setSpacing(14)
        w_layout.setContentsMargins(16, 20, 16, 12)

        api_label = QLabel("API 地址")
        api_label.setObjectName("formLabel")
        w_layout.addWidget(api_label)

        self.w_api = QLineEdit()
        self.w_api.setPlaceholderText("输入壁纸 API 地址...")
        self.w_api.setMinimumHeight(36)
        w_layout.addWidget(self.w_api)

        interval_label = QLabel("自动更换间隔")
        interval_label.setObjectName("formLabel")
        w_layout.addWidget(interval_label)

        self.w_interval = QSpinBox()
        self.w_interval.setRange(1, 1440)
        self.w_interval.setSuffix("  分钟")
        self.w_interval.setMinimumHeight(36)
        w_layout.addWidget(self.w_interval)

        w_layout.addSpacing(4)
        self.w_auto_change = ToggleSwitch("启用自动更换壁纸")
        w_layout.addWidget(self.w_auto_change)

        hint = QLabel("关闭后壁纸不会自动更换，但仍可手动点击「换一张」")
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        w_layout.addWidget(hint)

        w_layout.addStretch()

        api_hint = QLabel("默认 API：https://www.loliapi.com/acg/")
        api_hint.setObjectName("hintLabel")
        w_layout.addWidget(api_hint)

        self.tabs.addTab(w_tab, "  🖼 壁纸  ")

    def _setup_music_tab(self):
        m_tab = QWidget()
        m_layout = QVBoxLayout(m_tab)
        m_layout.setSpacing(12)
        m_layout.setContentsMargins(16, 20, 16, 12)

        source_label = QLabel("音乐来源")
        source_label.setObjectName("formLabel")
        m_layout.addWidget(source_label)

        self.m_source = QComboBox()
        self.m_source.addItem("🌐 在线 API", MUSIC_SOURCE_API)
        self.m_source.addItem("💾 本地曲库", MUSIC_SOURCE_LOCAL)
        self.m_source.setMinimumHeight(36)
        self.m_source.currentIndexChanged.connect(self._on_source_changed)
        m_layout.addWidget(self.m_source)

        sep1 = QFrame()
        sep1.setObjectName("separator")
        sep1.setFrameShape(QFrame.Shape.HLine)
        m_layout.addWidget(sep1)

        self.api_section = QWidget()
        api_layout = QVBoxLayout(self.api_section)
        api_layout.setContentsMargins(0, 0, 0, 0)
        api_layout.setSpacing(10)

        m_api_label = QLabel("API 地址")
        m_api_label.setObjectName("formLabel")
        api_layout.addWidget(m_api_label)

        self.m_api = QLineEdit()
        self.m_api.setPlaceholderText("输入音乐 API 地址...")
        self.m_api.setMinimumHeight(36)
        api_layout.addWidget(self.m_api)

        cat_label = QLabel("歌曲分类")
        cat_label.setObjectName("formLabel")
        api_layout.addWidget(cat_label)

        self.m_category = QComboBox()
        self.m_category.addItems(MUSIC_CATEGORIES)
        self.m_category.setMinimumHeight(36)
        api_layout.addWidget(self.m_category)

        m_layout.addWidget(self.api_section)

        self.local_section = QWidget()
        local_layout = QVBoxLayout(self.local_section)
        local_layout.setContentsMargins(0, 0, 0, 0)
        local_layout.setSpacing(8)

        db_label = QLabel("数据库文件")
        db_label.setObjectName("formLabel")
        local_layout.addWidget(db_label)

        self.m_db_path = QLineEdit()
        self.m_db_path.setPlaceholderText("music.db")
        self.m_db_path.setMinimumHeight(36)
        self.m_db_path.setReadOnly(True)
        local_layout.addWidget(self.m_db_path)

        self.db_info = QLabel("曲库：0 首歌曲")
        self.db_info.setObjectName("dbInfoLabel")
        local_layout.addWidget(self.db_info)

        m_layout.addWidget(self.local_section)
        self.local_section.hide()

        sep2 = QFrame()
        sep2.setObjectName("separator")
        sep2.setFrameShape(QFrame.Shape.HLine)
        m_layout.addWidget(sep2)

        self.m_auto_play = ToggleSwitch("启动时自动播放音乐")
        m_layout.addWidget(self.m_auto_play)

        hint2 = QLabel("开启后每次启动会自动获取随机歌曲并播放")
        hint2.setObjectName("hintLabel")
        hint2.setWordWrap(True)
        m_layout.addWidget(hint2)

        m_layout.addStretch()

        api_hint2 = QLabel("默认 API：https://api.suyanw.cn/api/wyrp.php")
        api_hint2.setObjectName("hintLabel")
        m_layout.addWidget(api_hint2)

        self.tabs.addTab(m_tab, "  🎵 音乐  ")

    def _setup_general_tab(self):
        g_tab = QWidget()
        g_layout = QVBoxLayout(g_tab)
        g_layout.setSpacing(14)
        g_layout.setContentsMargins(16, 24, 16, 12)

        section1 = QLabel("启动")
        section1.setObjectName("formLabel")
        g_layout.addWidget(section1)

        self.g_autostart = ToggleSwitch("开机自动启动")
        g_layout.addWidget(self.g_autostart)

        as_hint = QLabel("设置 Windows 登录时自动运行本程序")
        as_hint.setObjectName("hintLabel")
        g_layout.addWidget(as_hint)

        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFrameShape(QFrame.Shape.HLine)
        g_layout.addWidget(sep)

        section2 = QLabel("窗口行为")
        section2.setObjectName("formLabel")
        g_layout.addWidget(section2)

        self.g_tray = ToggleSwitch("关闭窗口时最小化到托盘")
        self.g_tray.setChecked(True)
        g_layout.addWidget(self.g_tray)

        tray_hint = QLabel("关闭后点击 ✕ 将直接退出程序")
        tray_hint.setObjectName("hintLabel")
        g_layout.addWidget(tray_hint)

        g_layout.addStretch()

        from utils.constants import APP_VERSION
        ver = QLabel(f"WallMusic v{APP_VERSION}")
        ver.setObjectName("versionLabel")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        g_layout.addWidget(ver)

        self.tabs.addTab(g_tab, "  ⚡ 通用  ")

    def _on_source_changed(self, index):
        source = self.m_source.currentData()
        if source == MUSIC_SOURCE_LOCAL:
            self.api_section.hide()
            self.local_section.show()
            self._update_db_info()
        else:
            self.api_section.show()
            self.local_section.hide()

    def _update_db_info(self):
        if self.music_manager:
            count = self.music_manager.local_db.song_count
            self.db_info.setText(f"曲库：{count} 首歌曲")
        else:
            self.db_info.setText("曲库：未知")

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
        idx = self.m_category.findText(cat)
        if idx >= 0:
            self.m_category.setCurrentIndex(idx)
        self.m_auto_play.setChecked(self.config.get("music.auto_play", False))

        self.m_db_path.setText(self.config.get("music.local_db_path", "music.db"))
        self._update_db_info()

        self.g_autostart.setChecked(AutoStartManager.is_enabled())
        self.g_tray.setChecked(self.config.get("app.minimize_to_tray", True))

    def _on_save(self):
        w_api = self.w_api.text().strip()
        m_api = self.m_api.text().strip()
        if not w_api:
            QMessageBox.warning(self, "提示", "壁纸 API 地址不能为空")
            return

        source = self.m_source.currentData()
        if source == MUSIC_SOURCE_API and not m_api:
            QMessageBox.warning(self, "提示", "音乐 API 地址不能为空")
            return

        self.config.set("wallpaper.api_url", w_api)
        self.config.set("wallpaper.interval_minutes", self.w_interval.value())
        self.config.set("wallpaper.auto_change", self.w_auto_change.isChecked())

        self.config.set("music.source", source)
        self.config.set("music.api_url", m_api)
        self.config.set("music.category", self.m_category.currentText())
        self.config.set("music.auto_play", self.m_auto_play.isChecked())

        self.config.set("app.minimize_to_tray", self.g_tray.isChecked())

        if self.music_manager and source != self.music_manager.music_source:
            self.music_manager.set_music_source(source)

        autostart_desired = self.g_autostart.isChecked()
        autostart_current = AutoStartManager.is_enabled()
        if autostart_desired != autostart_current:
            success = AutoStartManager.set_enabled(autostart_desired)
            if success:
                self.config.set("app.auto_start", autostart_desired)
            else:
                QMessageBox.warning(self, "提示", "设置开机启动失败，请尝试以管理员身份运行")
                return
        else:
            self.config.set("app.auto_start", autostart_desired)

        logger.info("设置已保存")
        self.accept()

    def _on_reset(self):
        r = QMessageBox.question(
            self, "确认", "恢复所有默认设置？\n（开机启动将被关闭）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if r == QMessageBox.StandardButton.Yes:
            self.config.reset()
            AutoStartManager.disable()
            self._load_values()
            logger.info("设置已重置为默认值")
