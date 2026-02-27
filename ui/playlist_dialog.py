"""播放列表管理对话框 - 分类系统 + 曲目管理 + 内嵌搜索 + 批量删除"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QWidget, QFrame,
    QSizePolicy, QMessageBox, QLineEdit, QComboBox, QMenu,
    QCheckBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QAction, QKeySequence

from core.music_manager import MusicManager
from utils.logger import logger
from utils.constants import SEARCH_DEBOUNCE_MS, SEARCH_RESULT_LIMIT


class PlaylistItem(QFrame):
    remove_requested = pyqtSignal(dict)
    play_clicked = pyqtSignal(dict)
    selection_changed = pyqtSignal(dict, bool)

    def __init__(self, song: dict, index: int, selection_mode: bool = False, parent=None):
        super().__init__(parent)
        self._song = song
        self._index = index
        self._selection_mode = selection_mode
        self._selected = False
        self.setObjectName("playlistItem")
        self.setFixedHeight(56)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

        self.checkbox = QCheckBox()
        self.checkbox.setObjectName("playlistCheckbox")
        self.checkbox.setFixedSize(20, 20)
        self.checkbox.setVisible(self._selection_mode)
        self.checkbox.stateChanged.connect(self._on_checkbox_changed)
        layout.addWidget(self.checkbox)

        index_label = QLabel(f"{self._index + 1}.")
        index_label.setObjectName("playlistIndex")
        index_label.setFixedWidth(36)
        index_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(index_label)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        name = self._song.get("name", "未知歌曲")
        artist = self._song.get("nickname", "") or self._song.get("artistsname", "")
        duration = self._song.get("duration", "")

        name_label = QLabel(name)
        name_label.setObjectName("playlistItemName")
        name_label.setFont(QFont("Microsoft YaHei", 11))

        detail_parts = []
        if artist:
            detail_parts.append(artist)
        if duration:
            detail_parts.append(duration)
        detail_label = QLabel(" · ".join(detail_parts) if detail_parts else "")
        detail_label.setObjectName("playlistItemDetail")

        info_layout.addWidget(name_label)
        info_layout.addWidget(detail_label)
        layout.addLayout(info_layout, stretch=1)

        play_btn = QPushButton("▶")
        play_btn.setObjectName("playlistPlayBtn")
        play_btn.setFixedSize(32, 32)
        play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        play_btn.setToolTip("播放")
        play_btn.clicked.connect(lambda: self.play_clicked.emit(self._song))
        layout.addWidget(play_btn)

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("playlistRemoveBtn")
        remove_btn.setFixedSize(32, 32)
        remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        remove_btn.setToolTip("移除")
        remove_btn.clicked.connect(lambda: self.remove_requested.emit(self._song))
        layout.addWidget(remove_btn)

    def _on_checkbox_changed(self, state):
        self._selected = state == Qt.CheckState.Checked.value
        self.selection_changed.emit(self._song, self._selected)

    def set_selection_mode(self, enabled: bool):
        self._selection_mode = enabled
        self.checkbox.setVisible(enabled)
        if not enabled:
            self.checkbox.setChecked(False)
            self._selected = False

    def is_selected(self) -> bool:
        return self._selected

    def set_selected(self, selected: bool):
        self._selected = selected
        self.checkbox.setChecked(selected)

    def update_index(self, index: int):
        self._index = index
        index_label = self.findChild(QLabel, "playlistIndex")
        if index_label:
            index_label.setText(f"{index + 1}.")


class CategoryItem(QFrame):
    selected = pyqtSignal(int)
    delete_requested = pyqtSignal(int)

    def __init__(self, category: dict, is_active: bool = False, parent=None):
        super().__init__(parent)
        self._category = category
        self._is_active = is_active
        self.setObjectName("categoryItem")
        self.setFixedHeight(36)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        name = self._category.get("name", "未命名")
        count = self._category.get("count", 0)

        name_label = QLabel(f"📁 {name} ({count})")
        name_label.setObjectName("categoryName")
        name_label.setFont(QFont("Microsoft YaHei", 10))
        layout.addWidget(name_label, stretch=1)

        if self._category.get("id", 0) != 1:
            delete_btn = QPushButton("✕")
            delete_btn.setObjectName("categoryDeleteBtn")
            delete_btn.setFixedSize(24, 24)
            delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            delete_btn.setToolTip("删除")
            delete_btn.clicked.connect(lambda: self.delete_requested.emit(self._category["id"]))
            layout.addWidget(delete_btn)

    def set_active(self, active: bool):
        self._is_active = active
        self.style().unpolish(self)
        self.style().polish(self)


class PlaylistDialog(QDialog):

    playlist_updated = pyqtSignal()
    song_play_requested = pyqtSignal(dict)
    play_from_index_requested = pyqtSignal(int, int)
    playlist_selected_for_play = pyqtSignal(int)

    def __init__(self, music_manager: MusicManager, parent=None):
        super().__init__(parent)
        self.music_mgr = music_manager
        self._items = []
        self._category_items = []
        self._current_category_id = 1
        self._current_songs = []
        self._selection_mode = False
        self._selected_songs = set()
        self._search_results = []
        self._search_result_widgets = []

        self.setWindowTitle("播放列表管理")
        self.setFixedSize(700, 700)
        self.setObjectName("playlistDialog")

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(SEARCH_DEBOUNCE_MS)
        self._search_timer.timeout.connect(self._do_search)

        self._setup_ui()
        self._apply_style()
        self._load_categories()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("📋 播放列表")
        title.setObjectName("playlistTitle")
        header.addWidget(title)
        header.addStretch()

        self.status_label = QLabel("")
        self.status_label.setObjectName("statusLabel")
        header.addWidget(self.status_label)

        self.count_label = QLabel("0 首歌曲")
        self.count_label.setObjectName("playlistCount")
        header.addWidget(self.count_label)
        layout.addLayout(header)

        line = QFrame()
        line.setObjectName("separator")
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        self.search_panel = QWidget()
        self.search_panel.setObjectName("searchPanel")
        search_layout = QHBoxLayout(self.search_panel)
        search_layout.setContentsMargins(0, 0, 0, 8)
        search_layout.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("playlistSearchInput")
        self.search_input.setPlaceholderText("搜索歌曲添加到列表...")
        self.search_input.setMinimumHeight(36)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        self.search_input.returnPressed.connect(self._do_search)
        search_layout.addWidget(self.search_input, stretch=1)

        self.search_btn = QPushButton("搜索")
        self.search_btn.setObjectName("playlistSearchBtn")
        self.search_btn.setFixedSize(72, 36)
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_btn.clicked.connect(self._do_search)
        search_layout.addWidget(self.search_btn)

        self.close_search_btn = QPushButton("✕")
        self.close_search_btn.setObjectName("closeSearchBtn")
        self.close_search_btn.setFixedSize(36, 36)
        self.close_search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_search_btn.setToolTip("关闭搜索")
        self.close_search_btn.clicked.connect(self._close_search_panel)
        search_layout.addWidget(self.close_search_btn)

        layout.addWidget(self.search_panel)
        self.search_panel.hide()

        self.search_results_panel = QWidget()
        self.search_results_panel.setObjectName("searchResultsPanel")
        sr_layout = QVBoxLayout(self.search_results_panel)
        sr_layout.setContentsMargins(0, 0, 0, 8)
        sr_layout.setSpacing(4)

        sr_header = QHBoxLayout()
        sr_title = QLabel("搜索结果")
        sr_title.setObjectName("srTitle")
        sr_header.addWidget(sr_title)
        sr_header.addStretch()
        self.sr_count_label = QLabel("")
        self.sr_count_label.setObjectName("srCountLabel")
        sr_header.addWidget(self.sr_count_label)
        sr_layout.addLayout(sr_header)

        self.sr_scroll = QScrollArea()
        self.sr_scroll.setObjectName("srScroll")
        self.sr_scroll.setWidgetResizable(True)
        self.sr_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sr_scroll.setMaximumHeight(200)

        self.sr_container = QWidget()
        self.sr_container_layout = QVBoxLayout(self.sr_container)
        self.sr_container_layout.setContentsMargins(0, 0, 0, 0)
        self.sr_container_layout.setSpacing(4)
        self.sr_container_layout.addStretch()
        self.sr_scroll.setWidget(self.sr_container)
        sr_layout.addWidget(self.sr_scroll)

        layout.addWidget(self.search_results_panel)
        self.search_results_panel.hide()

        content_split = QHBoxLayout()
        content_split.setSpacing(12)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        cat_header = QHBoxLayout()
        cat_title = QLabel("分类")
        cat_title.setObjectName("sectionTitle")
        cat_header.addWidget(cat_title)
        cat_header.addStretch()

        add_cat_btn = QPushButton("+")
        add_cat_btn.setObjectName("addCategoryBtn")
        add_cat_btn.setFixedSize(24, 24)
        add_cat_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_cat_btn.setToolTip("新建分类")
        add_cat_btn.clicked.connect(self._on_add_category)
        cat_header.addWidget(add_cat_btn)
        left_layout.addLayout(cat_header)

        cat_line = QFrame()
        cat_line.setObjectName("separator")
        cat_line.setFrameShape(QFrame.Shape.HLine)
        left_layout.addWidget(cat_line)

        self.categories_scroll = QScrollArea()
        self.categories_scroll.setObjectName("categoriesScroll")
        self.categories_scroll.setWidgetResizable(True)
        self.categories_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.categories_scroll.setFixedWidth(180)

        self.categories_container = QWidget()
        self.categories_layout = QVBoxLayout(self.categories_container)
        self.categories_layout.setContentsMargins(0, 0, 0, 0)
        self.categories_layout.setSpacing(4)
        self.categories_layout.addStretch()

        self.categories_scroll.setWidget(self.categories_container)
        left_layout.addWidget(self.categories_scroll)
        content_split.addWidget(left_panel)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.cat_name_label = QLabel("默认")
        self.cat_name_label.setObjectName("currentCategoryLabel")
        right_layout.addWidget(self.cat_name_label)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("playlistScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.items_container = QWidget()
        self.items_layout = QVBoxLayout(self.items_container)
        self.items_layout.setContentsMargins(0, 0, 0, 0)
        self.items_layout.setSpacing(4)
        self.items_layout.addStretch()

        self.scroll_area.setWidget(self.items_container)
        right_layout.addWidget(self.scroll_area, stretch=1)

        content_split.addWidget(right_panel)
        layout.addLayout(content_split, stretch=1)

        bottom = QHBoxLayout()

        self.edit_btn = QPushButton("编辑")
        self.edit_btn.setObjectName("playlistEditBtn")
        self.edit_btn.setCheckable(True)
        self.edit_btn.setFixedSize(60, 32)
        self.edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_btn.clicked.connect(self._toggle_selection_mode)
        bottom.addWidget(self.edit_btn)

        self.delete_selected_btn = QPushButton("删除选中")
        self.delete_selected_btn.setObjectName("deleteSelectedBtn")
        self.delete_selected_btn.setFixedSize(80, 32)
        self.delete_selected_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_selected_btn.clicked.connect(self._on_delete_selected)
        self.delete_selected_btn.hide()
        bottom.addWidget(self.delete_selected_btn)

        bottom.addStretch()

        self.close_btn = QPushButton("关闭")
        self.close_btn.setObjectName("playlistCloseBtn")
        self.close_btn.setFixedSize(60, 32)
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.accept)
        bottom.addWidget(self.close_btn)

        layout.addLayout(bottom)

    def _load_categories(self):
        try:
            categories = self.music_mgr.local_db.get_all_categories()
            logger.info(f"加载分类: {len(categories)} 个")
            self._clear_category_items()

            for cat in categories:
                cat_id = cat.get("id", 0)
                count = self.music_mgr.local_db.playlist_count_by_category(cat_id)
                cat["count"] = count
                item = CategoryItem(cat, is_active=(cat_id == self._current_category_id))
                item.selected.connect(self._on_category_selected)
                item.delete_requested.connect(self._on_delete_category)
                self.categories_layout.insertWidget(
                    self.categories_layout.count() - 1, item
                )
                self._category_items.append(item)

            self._load_playlist()
        except Exception as e:
            logger.error(f"加载分类失败: {e}")
            self._show_status("加载分类失败", "error")

    def _clear_category_items(self):
        while self.categories_layout.count() > 1:
            item = self.categories_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._category_items.clear()

    def _load_playlist(self):
        try:
            songs = self.music_mgr.local_db.playlist_get_by_category(self._current_category_id)
            logger.info(f"加载播放列表(分类{self._current_category_id}): {len(songs)} 首")
            self._current_songs = songs
            self._clear_items()
            self._selected_songs.clear()

            if not songs:
                self._show_empty_hint()
            else:
                self._hide_empty_hint()
                for i, song in enumerate(songs):
                    item = PlaylistItem(song, i, selection_mode=self._selection_mode)
                    item.play_clicked.connect(self._on_play_song)
                    item.remove_requested.connect(self._on_remove_song)
                    item.selection_changed.connect(self._on_selection_changed)
                    self.items_layout.insertWidget(self.items_layout.count() - 1, item)
                    self._items.append(item)

            cat_name = self._get_category_name(self._current_category_id)
            self.cat_name_label.setText(cat_name)
            self.count_label.setText(f"{len(songs)} 首歌曲")
            self._update_selection_ui()
        except Exception as e:
            logger.error(f"加载播放列表失败: {e}")
            self._show_status("加载播放列表失败", "error")

    def _on_play_song(self, song: dict):
        idx = -1
        for i, s in enumerate(self._current_songs):
            if s.get("id") == song.get("id"):
                idx = i
                break
        self.song_play_requested.emit(song)
        self.play_from_index_requested.emit(self._current_category_id, idx)
        logger.info(f"播放列表播放: {song.get('name', '')} (索引: {idx})")

    def _clear_items(self):
        while self.items_layout.count() > 1:
            item = self.items_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._items.clear()

    def _show_empty_hint(self):
        if not hasattr(self, '_empty_hint_label'):
            self._empty_hint_label = QLabel("播放列表为空\n点击「添加歌曲」搜索并添加音乐")
            self._empty_hint_label.setObjectName("emptyHintLabel")
            self._empty_hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._empty_hint_label.setStyleSheet("""
                QLabel#emptyHintLabel {
                    color: #6c7086;
                    font-size: 13px;
                    padding: 40px;
                }
            """)
        self.items_layout.insertWidget(0, self._empty_hint_label)

    def _hide_empty_hint(self):
        if hasattr(self, '_empty_hint_label') and self._empty_hint_label:
            self._empty_hint_label.setParent(None)

    def _get_category_name(self, cat_id: int) -> str:
        for item in self._category_items:
            if item._category.get("id") == cat_id:
                return item._category.get("name", "未命名")
        return "未命名"

    def _on_category_selected(self, cat_id: int):
        self._current_category_id = cat_id
        for item in self._category_items:
            item.set_active(item._category.get("id") == cat_id)
        self._load_playlist()
        if self.search_results_panel.isVisible():
            self._display_search_results()

    def _on_add_category(self):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "新建分类", "分类名称:")
        if ok and name.strip():
            if self.music_mgr.local_db.create_category(name):
                self._load_categories()
                logger.info(f"创建分类: {name}")
            else:
                QMessageBox.warning(self, "提示", "创建分类失败，名称可能已存在")

    def _on_delete_category(self, cat_id: int):
        if cat_id == 1:
            QMessageBox.warning(self, "提示", "默认分类不能删除")
            return
        r = QMessageBox.question(
            self, "确认", "确定要删除此分类吗？\n分类中的歌曲也会被移除。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if r == QMessageBox.StandardButton.Yes:
            if self.music_mgr.local_db.delete_category(cat_id):
                self._current_category_id = 1
                self._load_categories()
                logger.info(f"删除分类: {cat_id}")

    def _on_remove_song(self, song: dict):
        sid = song.get("id", 0)
        if sid and self.music_mgr.local_db.playlist_remove(sid):
            self._load_playlist()
            self._load_categories()
            self.playlist_updated.emit()
            if self.search_results_panel.isVisible():
                self._display_search_results()
            logger.info(f"从播放列表移除: {song.get('name', '')}")

    def _toggle_search_panel(self):
        if self.search_panel.isVisible():
            self._close_search_panel()
        else:
            self.search_panel.show()
            self.search_results_panel.show()
            self.search_input.setFocus()

    def _close_search_panel(self):
        self.search_panel.hide()
        self.search_results_panel.hide()
        self.search_input.clear()
        self._clear_search_results()

    def _on_search_text_changed(self, text):
        self._search_timer.start()

    def _do_search(self):
        self._search_timer.stop()
        keyword = self.search_input.text().strip()
        if not keyword:
            self._clear_search_results()
            return

        self._search_results = self.music_mgr.local_db.search_full(keyword, SEARCH_RESULT_LIMIT)
        self._display_search_results()

    def _clear_search_results(self):
        while self.sr_container_layout.count() > 1:
            item = self.sr_container_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._search_result_widgets.clear()
        self.sr_count_label.setText("")

    def _display_search_results(self):
        self._clear_search_results()

        if not self._search_results:
            self.sr_count_label.setText("未找到结果")
            return

        for song in self._search_results:
            sid = song.get("id", 0)
            in_pl = self.music_mgr.local_db.playlist_contains(sid, self._current_category_id)
            item = self._create_search_result_item(song, in_pl)
            self.sr_container_layout.insertWidget(self.sr_container_layout.count() - 1, item)
            self._search_result_widgets.append(item)

        self.sr_count_label.setText(f"找到 {len(self._search_results)} 首")

    def _create_search_result_item(self, song: dict, in_playlist: bool) -> QFrame:
        item = QFrame()
        item.setObjectName("srItem")
        item.setFixedHeight(44)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        name = song.get("name", "未知")
        artist = song.get("nickname", "") or song.get("artistsname", "")

        info_label = QLabel(f"{name} - {artist}" if artist else name)
        info_label.setObjectName("srItemName")
        layout.addWidget(info_label, stretch=1)

        add_btn = QPushButton("✓" if in_playlist else "+")
        add_btn.setObjectName("srAddBtn" if not in_playlist else "srAddedBtn")
        add_btn.setFixedSize(28, 28)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.setToolTip("已在列表" if in_playlist else "添加")
        add_btn.setEnabled(not in_playlist)
        add_btn.clicked.connect(lambda checked=False, s=song, b=add_btn: self._on_add_to_playlist(s, b))
        layout.addWidget(add_btn)

        return item

    def _on_add_to_playlist(self, song: dict, btn: QPushButton):
        sid = song.get("id", 0)
        if sid and self.music_mgr.local_db.playlist_add(sid, self._current_category_id):
            btn.setText("✓")
            btn.setObjectName("srAddedBtn")
            btn.setEnabled(False)
            btn.setToolTip("已在列表")
            self.style().unpolish(btn)
            self.style().polish(btn)
            self._load_playlist()
            self._load_categories()
            self.playlist_updated.emit()
            if self.search_results_panel.isVisible():
                self._display_search_results()
            self._show_status(f"已添加: {song.get('name', '')}", "success")
            logger.info(f"添加到播放列表: {song.get('name', '')}")

    def _toggle_selection_mode(self):
        self._selection_mode = self.edit_btn.isChecked()
        for item in self._items:
            item.set_selection_mode(self._selection_mode)
        self._update_selection_ui()
        if not self._selection_mode:
            self._selected_songs.clear()

    def _update_selection_ui(self):
        if self._selection_mode:
            self.delete_selected_btn.show()
            count = len(self._selected_songs)
            self.delete_selected_btn.setText(f"删除({count})" if count > 0 else "删除选中")
            self.delete_selected_btn.setEnabled(count > 0)
        else:
            self.delete_selected_btn.hide()

    def _on_selection_changed(self, song: dict, selected: bool):
        sid = song.get("id")
        if selected:
            self._selected_songs.add(sid)
        else:
            self._selected_songs.discard(sid)
        self._update_selection_ui()

    def _on_delete_selected(self):
        if not self._selected_songs:
            return
        count = len(self._selected_songs)
        r = QMessageBox.question(
            self, "确认", f"确定要删除选中的 {count} 首歌曲吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if r == QMessageBox.StandardButton.Yes:
            deleted = 0
            for sid in list(self._selected_songs):
                if self.music_mgr.local_db.playlist_remove(sid):
                    deleted += 1
            self._selected_songs.clear()
            self._load_playlist()
            self._load_categories()
            self.playlist_updated.emit()
            if self.search_results_panel.isVisible():
                self._display_search_results()
            self._show_status(f"已删除 {deleted} 首歌曲", "success")
            logger.info(f"批量删除: {deleted} 首")

    def _show_status(self, message: str, status_type: str = "info"):
        colors = {
            "success": "#a6e3a1",
            "error": "#f38ba8",
            "info": "#89b4fa"
        }
        color = colors.get(status_type, "#89b4fa")
        self.status_label.setText(message)
        self.status_label.setStyleSheet(f"color: {color}; font-size: 11px;")
        QTimer.singleShot(3000, lambda: self.status_label.setText(""))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete and self._selection_mode:
            self._on_delete_selected()
        elif event.key() == Qt.Key.Key_Escape:
            if self._selection_mode:
                self.edit_btn.setChecked(False)
                self._toggle_selection_mode()
            elif self.search_panel.isVisible():
                self._close_search_panel()
        elif event.key() == Qt.Key.Key_A and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            if self._selection_mode:
                for item in self._items:
                    item.set_selected(True)
                    self._selected_songs.add(item._song.get("id"))
                self._update_selection_ui()
        else:
            super().keyPressEvent(event)

    def _apply_style(self):
        self.setStyleSheet("""
            QDialog#playlistDialog {
                background-color: #1e1e2e;
                border: 1px solid #313244;
            }
            QLabel#playlistTitle {
                color: #cdd6f4;
                font-size: 16px;
                font-weight: bold;
            }
            QLabel#playlistCount {
                color: #9399b2;
                font-size: 12px;
            }
            QLabel#sectionTitle {
                color: #cdd6f4;
                font-size: 12px;
                font-weight: bold;
            }
            QLabel#currentCategoryLabel {
                color: #89b4fa;
                font-size: 13px;
                font-weight: bold;
            }
            QFrame#separator {
                background-color: #3e3e55;
                max-height: 1px;
            }
            QScrollArea#categoriesScroll, QScrollArea#playlistScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#categoriesScroll QWidget, QScrollArea#playlistScroll QWidget {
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
            QFrame#categoryItem {
                background-color: #252536;
                border: 1px solid #2e2e42;
                border-radius: 8px;
            }
            QFrame#categoryItem[active="true"] {
                background-color: #363649;
                border-color: #89b4fa;
            }
            QFrame#categoryItem:hover {
                border-color: #45475a;
            }
            QLabel#categoryName {
                color: #cdd6f4;
                font-size: 11px;
            }
            QPushButton#categoryEditBtn, QPushButton#categoryDeleteBtn {
                background-color: transparent;
                color: #6c7086;
                border: none;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton#categoryEditBtn:hover, QPushButton#categoryDeleteBtn:hover {
                background-color: #313244;
                color: #cdd6f4;
            }
            QPushButton#addCategoryBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton#addCategoryBtn:hover {
                background-color: #74c7ec;
            }
            QFrame#playlistItem {
                background-color: #252536;
                border: 1px solid #2e2e42;
                border-radius: 10px;
            }
            QFrame#playlistItem:hover {
                border-color: #45475a;
                background-color: #2a2a3e;
            }
            QLabel#playlistIndex {
                color: #6c7086;
                font-size: 12px;
                font-weight: bold;
            }
            QLabel#playlistItemName {
                color: #cdd6f4;
                font-size: 12px;
                font-weight: bold;
            }
            QLabel#playlistItemDetail {
                color: #9399b2;
                font-size: 10px;
            }
            QPushButton#playlistRemoveBtn {
                background-color: #363649;
                color: #f38ba8;
                border: 1px solid #3e3e55;
                border-radius: 16px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton#playlistRemoveBtn:hover {
                background-color: #3e3e55;
                border-color: #f38ba8;
            }
            QPushButton#playlistPlayBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 16px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton#playlistPlayBtn:hover {
                background-color: #74c7ec;
            }
            QPushButton#playlistClearBtn {
                background-color: #363649;
                color: #f38ba8;
                border: 1px solid #3e3e55;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#playlistClearBtn:hover {
                background-color: #3e3e55;
                border-color: #f38ba8;
            }
            QPushButton#playlistCloseBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#playlistCloseBtn:hover {
                background-color: #74c7ec;
            }
            QPushButton#playlistPlayBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#playlistPlayBtn:hover {
                background-color: #74c7ec;
            }
            QPushButton#playlistPlayBtn:disabled {
                background-color: #363649;
                color: #6c7086;
            }
            QLabel#statusLabel {
                color: #89b4fa;
                font-size: 11px;
            }
            QWidget#searchPanel {
                background: transparent;
            }
            QLineEdit#playlistSearchInput {
                background-color: #1a1a2e;
                color: #cdd6f4;
                border: 1px solid #3e3e55;
                border-radius: 8px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QLineEdit#playlistSearchInput:focus {
                border-color: #89b4fa;
            }
            QPushButton#playlistSearchBtn {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 8px;
                font-weight: bold;
            }
            QPushButton#playlistSearchBtn:hover {
                background-color: #74c7ec;
            }
            QPushButton#closeSearchBtn {
                background-color: transparent;
                color: #6c7086;
                border: 1px solid #3e3e55;
                border-radius: 18px;
            }
            QPushButton#closeSearchBtn:hover {
                background-color: #313244;
                color: #cdd6f4;
            }
            QWidget#searchResultsPanel {
                background: transparent;
            }
            QLabel#srTitle {
                color: #9399b2;
                font-size: 11px;
            }
            QLabel#srCountLabel {
                color: #6c7086;
                font-size: 10px;
            }
            QScrollArea#srScroll {
                background: transparent;
                border: 1px solid #2e2e42;
                border-radius: 8px;
            }
            QFrame#srItem {
                background-color: #252536;
                border-radius: 6px;
            }
            QFrame#srItem:hover {
                background-color: #2a2a3e;
            }
            QLabel#srItemName {
                color: #cdd6f4;
                font-size: 11px;
            }
            QPushButton#srAddBtn {
                background-color: #363649;
                color: #a6e3a1;
                border: 1px solid #3e3e55;
                border-radius: 14px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton#srAddBtn:hover {
                background-color: #3e3e55;
                border-color: #a6e3a1;
            }
            QPushButton#srAddedBtn {
                background-color: #2a3a2e;
                color: #a6e3a1;
                border: 1px solid #a6e3a1;
                border-radius: 14px;
                font-size: 12px;
            }
            QPushButton#srAddedBtn:disabled {
                background-color: #2a3a2e;
                color: #6a9a6e;
                border-color: #4a6a4e;
            }
            QPushButton#playlistAddBtn {
                background-color: #363649;
                color: #89b4fa;
                border: 1px solid #3e3e55;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#playlistAddBtn:hover {
                background-color: #3e3e55;
                border-color: #89b4fa;
            }
            QPushButton#playlistEditBtn {
                background-color: #363649;
                color: #9399b2;
                border: 1px solid #3e3e55;
                border-radius: 8px;
                font-size: 11px;
            }
            QPushButton#playlistEditBtn:hover {
                background-color: #3e3e55;
                color: #cdd6f4;
            }
            QPushButton#playlistEditBtn:checked {
                background-color: #89b4fa;
                color: #1e1e2e;
                border-color: #89b4fa;
            }
            QPushButton#deleteSelectedBtn {
                background-color: #f38ba8;
                color: #1e1e2e;
                border: none;
                border-radius: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#deleteSelectedBtn:hover {
                background-color: #eba0ac;
            }
            QPushButton#deleteSelectedBtn:disabled {
                background-color: #363649;
                color: #6c7086;
            }
            QCheckBox#playlistCheckbox {
                spacing: 0;
            }
            QCheckBox#playlistCheckbox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 2px solid #45475a;
                background-color: transparent;
            }
            QCheckBox#playlistCheckbox::indicator:checked {
                background-color: #89b4fa;
                border-color: #89b4fa;
            }
            QCheckBox#playlistCheckbox::indicator:hover {
                border-color: #89b4fa;
            }
        """)
