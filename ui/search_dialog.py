"""搜索对话框 - 搜索本地数据库 + 添加到播放列表 + 播放"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QScrollArea, QWidget,
    QFrame, QSizePolicy, QComboBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont

from core.music_manager import MusicManager
from utils.logger import logger
from utils.constants import SEARCH_DEBOUNCE_MS, SEARCH_RESULT_LIMIT


class SearchResultItem(QFrame):
    play_clicked = pyqtSignal(dict)
    add_clicked = pyqtSignal(dict)

    def __init__(self, song: dict, is_in_playlist: bool = False, parent=None):
        super().__init__(parent)
        self._song = song
        self._in_playlist = is_in_playlist
        self.setObjectName("searchResultItem")
        self.setFixedHeight(56)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        name = self._song.get("name", "未知")
        artist = self._song.get("nickname", "") or self._song.get("artistsname", "")
        duration = self._song.get("duration", "")

        name_label = QLabel(name)
        name_label.setObjectName("searchItemName")
        name_label.setFont(QFont("Microsoft YaHei", 11))

        detail_parts = []
        if artist:
            detail_parts.append(artist)
        if duration:
            detail_parts.append(duration)
        detail_label = QLabel(" · ".join(detail_parts) if detail_parts else "")
        detail_label.setObjectName("searchItemDetail")

        info_layout.addWidget(name_label)
        info_layout.addWidget(detail_label)
        layout.addLayout(info_layout, stretch=1)

        play_btn = QPushButton("▶")
        play_btn.setObjectName("searchPlayBtn")
        play_btn.setFixedSize(36, 36)
        play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        play_btn.setToolTip("播放")
        play_btn.clicked.connect(lambda: self.play_clicked.emit(self._song))
        layout.addWidget(play_btn)

        self._add_btn = QPushButton("✓" if self._in_playlist else "+")
        self._add_btn.setObjectName("searchAddBtn" if not self._in_playlist else "searchAddedBtn")
        self._add_btn.setFixedSize(36, 36)
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.setToolTip("已在播放列表" if self._in_playlist else "添加到播放列表")
        self._add_btn.setEnabled(not self._in_playlist)
        self._add_btn.clicked.connect(lambda: self.add_clicked.emit(self._song))
        layout.addWidget(self._add_btn)

    def mark_added(self):
        self._in_playlist = True
        self._add_btn.setText("✓")
        self._add_btn.setObjectName("searchAddedBtn")
        self._add_btn.setEnabled(False)
        self._add_btn.setToolTip("已在播放列表")
        self._add_btn.setStyleSheet("")
        self.style().unpolish(self._add_btn)
        self.style().polish(self._add_btn)


class SearchDialog(QDialog):

    play_song = pyqtSignal(dict)
    play_all_results = pyqtSignal(list)

    def __init__(self, music_manager: MusicManager, parent=None):
        super().__init__(parent)
        self.music_mgr = music_manager
        self._results = []
        self._result_widgets = []

        self.setWindowTitle("搜索音乐")
        self.setFixedSize(480, 600)
        self.setObjectName("searchDialog")

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(SEARCH_DEBOUNCE_MS)
        self._search_timer.timeout.connect(self._do_search)

        self._setup_ui()
        self._apply_style()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        title = QLabel("🔍 搜索音乐")
        title.setObjectName("searchTitle")
        layout.addWidget(title)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("输入歌曲名或歌手名...")
        self.search_input.setMinimumHeight(40)
        self.search_input.textChanged.connect(self._on_text_changed)
        self.search_input.returnPressed.connect(self._do_search)

        self.search_btn = QPushButton("搜索")
        self.search_btn.setObjectName("searchBtn")
        self.search_btn.setFixedSize(72, 40)
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_btn.clicked.connect(self._do_search)

        search_row.addWidget(self.search_input, stretch=1)
        search_row.addWidget(self.search_btn)
        layout.addLayout(search_row)

        cat_row = QHBoxLayout()
        cat_label = QLabel("添加到:")
        cat_label.setObjectName("catLabel")
        self.category_combo = QComboBox()
        self.category_combo.setObjectName("categoryCombo")
        self._load_categories()
        cat_row.addWidget(cat_label)
        cat_row.addWidget(self.category_combo)
        cat_row.addStretch()
        layout.addLayout(cat_row)

        line = QFrame()
        line.setObjectName("separator")
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("searchScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.results_container = QWidget()
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(0, 0, 0, 0)
        self.results_layout.setSpacing(4)
        self.results_layout.addStretch()

        self.scroll_area.setWidget(self.results_container)
        layout.addWidget(self.scroll_area, stretch=1)

        bottom = QHBoxLayout()
        self.status_label = QLabel("")
        self.status_label.setObjectName("searchStatus")

        self.play_all_btn = QPushButton("▶ 播放全部")
        self.play_all_btn.setObjectName("searchPlayAllBtn")
        self.play_all_btn.setFixedSize(100, 32)
        self.play_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_all_btn.clicked.connect(self._on_play_all)
        self.play_all_btn.hide()

        self.add_all_btn = QPushButton("+ 全部添加")
        self.add_all_btn.setObjectName("searchAddAllBtn")
        self.add_all_btn.setFixedSize(100, 32)
        self.add_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_all_btn.clicked.connect(self._on_add_all)
        self.add_all_btn.hide()

        bottom.addWidget(self.status_label)
        bottom.addStretch()
        bottom.addWidget(self.play_all_btn)
        bottom.addSpacing(6)
        bottom.addWidget(self.add_all_btn)
        layout.addLayout(bottom)

    def _on_text_changed(self, text):
        self._search_timer.start()

    def _load_categories(self):
        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        categories = self.music_mgr.local_db.get_all_categories()
        for cat in categories:
            self.category_combo.addItem(cat["name"], cat["id"])
        self.category_combo.blockSignals(False)
        self.category_combo.currentIndexChanged.connect(self._on_category_changed)

    def _on_category_changed(self, index):
        if self._results:
            self._display_results()

    def _do_search(self):
        self._search_timer.stop()
        keyword = self.search_input.text().strip()
        if not keyword:
            self._clear_results()
            self.status_label.setText("")
            return

        self.status_label.setText("搜索中...")
        self._results = self.music_mgr.local_db.search_full(keyword, SEARCH_RESULT_LIMIT)
        self._display_results()

    def _clear_results(self):
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._result_widgets.clear()
        self.play_all_btn.hide()
        self.add_all_btn.hide()

    def _display_results(self):
        self._clear_results()

        if not self._results:
            self.status_label.setText("未找到结果")
            empty = QLabel("没有找到匹配的歌曲")
            empty.setObjectName("searchEmpty")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(80)
            self.results_layout.insertWidget(0, empty)
            return

        db = self.music_mgr.local_db
        cat_id = self.category_combo.currentData() or 1
        for song in self._results:
            sid = song.get("id", 0)
            in_pl = db.playlist_contains(sid, cat_id) if sid else False
            item = SearchResultItem(song, is_in_playlist=in_pl)
            item.play_clicked.connect(self._on_play_song)
            item.add_clicked.connect(self._on_add_song)
            self.results_layout.insertWidget(self.results_layout.count() - 1, item)
            self._result_widgets.append(item)

        self.status_label.setText(f"找到 {len(self._results)} 首")
        self.play_all_btn.show()
        self.add_all_btn.show()

    def _on_play_song(self, song: dict):
        self.play_song.emit(song)
        self.status_label.setText(f"▶ 正在播放: {song.get('name', '')}")

    def _on_add_song(self, song: dict):
        sid = song.get("id", 0)
        cat_id = self.category_combo.currentData() or 1
        if sid and self.music_mgr.local_db.playlist_add(sid, cat_id):
            for w in self._result_widgets:
                if w._song.get("id") == sid:
                    w.mark_added()
                    break
            self.music_mgr.refresh_playlist()
            self.status_label.setText(f"✓ 已添加: {song.get('name', '')}")
            logger.info(f"添加到播放列表: {song.get('name', '')} (分类ID: {cat_id})")
        else:
            self.status_label.setText("✗ 添加失败")

    def _on_play_all(self):
        if self._results:
            self.play_all_results.emit(self._results)
            self.status_label.setText(f"▶ 播放全部 {len(self._results)} 首")

    def _on_add_all(self):
        ids = [s.get("id") for s in self._results if s.get("id")]
        cat_id = self.category_combo.currentData() or 1
        added = self.music_mgr.local_db.playlist_add_batch(ids, cat_id)
        self.music_mgr.refresh_playlist()
        for w in self._result_widgets:
            w.mark_added()
        self.status_label.setText(f"✓ 已添加 {added} 首到播放列表")

    def _apply_style(self):
        self.setStyleSheet("""
            QDialog#searchDialog {
                background-color: #1e1e2e;
                border: 1px solid #313244;
            }
            QLabel#searchTitle {
                color: #cdd6f4;
                font-size: 16px;
                font-weight: bold;
            }
            QLineEdit#searchInput {
                background-color: #1a1a2e;
                color: #ffffff;
                border: 1px solid #3e3e55;
                border-radius: 10px;
                padding: 8px 14px;
                font-size: 13px;
                selection-background-color: #45475a;
            }
            QLineEdit#searchInput:focus {
                border-color: #89b4fa;
            }
            QLineEdit#searchInput::placeholder {
                color: #6c7086;
            }
            QPushButton#searchBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 10px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton#searchBtn:hover { background-color: #74c7ec; }
            QPushButton#searchBtn:pressed { background-color: #b4befe; }

            QLabel#catLabel {
                color: #9399b2;
                font-size: 12px;
            }
            QComboBox#categoryCombo {
                background-color: #1a1a2e;
                color: #cdd6f4;
                border: 1px solid #3e3e55;
                border-radius: 6px;
                padding: 4px 10px;
                min-width: 100px;
            }
            QComboBox#categoryCombo::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox#categoryCombo QAbstractItemView {
                background-color: #252536;
                color: #cdd6f4;
                selection-background-color: #363649;
                border: 1px solid #3e3e55;
                border-radius: 4px;
            }

            QFrame#separator {
                background-color: #3e3e55;
                max-height: 1px;
            }
            QScrollArea#searchScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#searchScroll QWidget {
                background: transparent;
            }
            QScrollBar:vertical {
                background: transparent; width: 6px;
            }
            QScrollBar::handle:vertical {
                background: #45475a; border-radius: 3px; min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }

            QFrame#searchResultItem {
                background-color: #252536;
                border: 1px solid #2e2e42;
                border-radius: 10px;
            }
            QFrame#searchResultItem:hover {
                border-color: #45475a;
                background-color: #2a2a3e;
            }
            QLabel#searchItemName {
                color: #cdd6f4;
                font-size: 12px;
                font-weight: bold;
            }
            QLabel#searchItemDetail {
                color: #9399b2;
                font-size: 10px;
            }
            QPushButton#searchPlayBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 18px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton#searchPlayBtn:hover { background-color: #74c7ec; }
            QPushButton#searchAddBtn {
                background-color: #363649;
                color: #a6e3a1;
                border: 1px solid #3e3e55;
                border-radius: 18px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton#searchAddBtn:hover {
                background-color: #3e3e55;
                border-color: #a6e3a1;
            }
            QPushButton#searchAddedBtn {
                background-color: #2a3a2e;
                color: #a6e3a1;
                border: 1px solid #a6e3a1;
                border-radius: 18px;
                font-size: 14px;
            }
            QPushButton#searchAddedBtn:disabled {
                background-color: #2a3a2e;
                color: #6a9a6e;
                border-color: #4a6a4e;
            }
            QLabel#searchStatus {
                color: #9399b2;
                font-size: 11px;
            }
            QLabel#searchEmpty {
                color: #6c7086;
                font-size: 12px;
            }
            QPushButton#searchPlayAllBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#searchPlayAllBtn:hover { background-color: #74c7ec; }
            QPushButton#searchAddAllBtn {
                background-color: #363649;
                color: #a6e3a1;
                border: 1px solid #3e3e55;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#searchAddAllBtn:hover {
                background-color: #3e3e55;
                border-color: #a6e3a1;
            }
        """)
