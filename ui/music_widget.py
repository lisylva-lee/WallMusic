"""音乐控制面板 - 完整播放源选择栏"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QFrame, QComboBox
)
from PyQt6.QtCore import Qt, QSize, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap, QImage, QPainter, QPainterPath, QColor, QPolygonF, QIcon
from PyQt6.QtCore import QPointF, QRectF

from core.music_manager import MusicManager
from ui.lyric_widget import LyricWidget
from utils.constants import COVER_MAX_DIMENSION, MUSIC_SOURCE_API, MUSIC_SOURCE_LOCAL, PLAY_MODE_DATABASE, PLAY_MODE_PLAYLIST
from utils.formatting import format_duration, truncate_text


class RoundCoverLabel(QLabel):
    def __init__(self, size=120, radius=14, parent=None):
        super().__init__(parent)
        self._size = size
        self._radius = radius
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_cover(self, pixmap: QPixmap):
        if pixmap.isNull():
            return
        src_max = max(pixmap.width(), pixmap.height())
        if src_max > COVER_MAX_DIMENSION:
            pixmap = pixmap.scaled(COVER_MAX_DIMENSION, COVER_MAX_DIMENSION,
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.FastTransformation)
        scaled = pixmap.scaled(self._size, self._size,
                               Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
        x = (scaled.width() - self._size) // 2
        y = (scaled.height() - self._size) // 2
        cropped = scaled.copy(x, y, self._size, self._size)
        result = QPixmap(self._size, self._size)
        result.fill(Qt.GlobalColor.transparent)
        p = QPainter(result)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self._size, self._size, self._radius, self._radius)
        p.setClipPath(path)
        p.drawPixmap(0, 0, cropped)
        p.end()
        self.setPixmap(result)

    def clear_cover(self):
        self.clear()
        self.setText("🎵")


def _icon(size, color, draw_fn) -> QIcon:
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    draw_fn(p, size)
    p.end()
    return QIcon(px)

def _create_play_icon(sz=24, c="#1e1e2e"):
    def draw(p, s):
        m = s * 0.22
        p.drawPolygon(QPolygonF([QPointF(m+s*0.08, m*0.8), QPointF(s-m*0.8, s/2), QPointF(m+s*0.08, s-m*0.8)]))
    return _icon(sz, c, draw)

def _create_pause_icon(sz=24, c="#1e1e2e"):
    def draw(p, s):
        bw, my, gap = s*0.18, s*0.22, s*0.08
        h, r = s-my*2, s*0.18*0.35
        p.drawRoundedRect(QRectF(s/2-gap-bw, my, bw, h), r, r)
        p.drawRoundedRect(QRectF(s/2+gap, my, bw, h), r, r)
    return _icon(sz, c, draw)

def _create_next_icon(sz=20, c="#bac2de"):
    def draw(p, s):
        m = s*0.2; mid = s/2
        p.drawPolygon(QPolygonF([QPointF(m,m), QPointF(s*0.5,mid), QPointF(m,s-m)]))
        p.drawPolygon(QPolygonF([QPointF(s*0.42,m), QPointF(s*0.72,mid), QPointF(s*0.42,s-m)]))
        bw = s*0.1
        p.drawRoundedRect(QRectF(s*0.75, m, bw, s-m*2), bw*0.3, bw*0.3)
    return _icon(sz, c, draw)

def _create_random_icon(sz=20, c="#bac2de"):
    def draw(p, s):
        m = s * 0.18
        w = s * 0.08
        p.drawRoundedRect(QRectF(m, m, w, s*0.25), w*0.3, w*0.3)
        p.drawRoundedRect(QRectF(m, s-m-s*0.25, w, s*0.25), w*0.3, w*0.3)
        p.drawRoundedRect(QRectF(s-m-w, m, w, s*0.25), w*0.3, w*0.3)
        p.drawRoundedRect(QRectF(s-m-w, s-m-s*0.25, w, s*0.25), w*0.3, w*0.3)
        cx, cy = s/2, s/2
        r = s * 0.22
        p.drawEllipse(QPointF(cx, cy), r, r)
    return _icon(sz, c, draw)


_COVER_DEFAULT_STYLE = """
    QLabel#coverLabel {
        background-color: #252536; border-radius: 14px;
        font-size: 32px; color: #45475a;
    }
"""


class SourceButton(QPushButton):
    def __init__(self, text, action_type, parent=None):
        super().__init__(text, parent)
        self._action_type = action_type
        self.setObjectName("sourceBtn")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(28)

    @property
    def action_type(self):
        return self._action_type


class MusicWidget(QWidget):

    search_requested = pyqtSignal()
    playlist_requested = pyqtSignal()
    playlist_mode_requested = pyqtSignal()
    api_mode_requested = pyqtSignal()
    database_mode_requested = pyqtSignal()
    random_play_requested = pyqtSignal()
    playlist_selected = pyqtSignal(int)

    def __init__(self, music_manager: MusicManager, parent=None):
        super().__init__(parent)
        self.music_mgr = music_manager
        self.setObjectName("musicWidget")
        self._is_slider_pressed = False
        self._is_playing = False
        self._cached_current_second = -1
        self._cached_total_ms = -1

        self._icon_play = _create_play_icon(28)
        self._icon_pause = _create_pause_icon(28)
        self._icon_next = _create_next_icon(22)
        self._icon_random = _create_random_icon(22)

        self._volume_save_timer = QTimer(self)
        self._volume_save_timer.setSingleShot(True)
        self._volume_save_timer.setInterval(500)
        self._volume_save_timer.timeout.connect(self._save_volume)
        self._pending_volume = -1

        self._source_btns = []

        self._setup_ui()
        self._connect_signals()
        self._update_pl_count()
        self._load_categories()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 4, 16, 12)

        card = QFrame()
        card.setObjectName("musicCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 14, 20, 16)
        cl.setSpacing(0)

        header = QHBoxLayout()
        header.addWidget(QLabel("🎵", styleSheet="font-size:18px;"))
        header.addSpacing(4)
        t = QLabel("音乐")
        t.setObjectName("cardTitle")
        header.addWidget(t)
        header.addStretch()

        self.search_btn = QPushButton("🔍")
        self.search_btn.setObjectName("searchOpenBtn")
        self.search_btn.setFixedSize(32, 32)
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_btn.setToolTip("搜索音乐")
        self.search_btn.clicked.connect(self.search_requested.emit)
        header.addWidget(self.search_btn)

        header.addSpacing(4)
        self.loading_dot = QLabel("")
        self.loading_dot.setObjectName("loadingDot")
        header.addWidget(self.loading_dot)
        cl.addLayout(header)
        cl.addSpacing(6)

        source_row = QHBoxLayout()
        source_row.setSpacing(6)

        self._btn_api = SourceButton("🌐 API", "api")
        self._btn_db = SourceButton("📀 数据库", "database")
        self._btn_pl = SourceButton("📋 播放列表", "playlist")

        self._source_btns = [self._btn_api, self._btn_db, self._btn_pl]
        self._btn_api.setChecked(True)

        for btn in self._source_btns:
            btn.clicked.connect(self._on_source_btn_clicked)
            source_row.addWidget(btn)

        source_row.addStretch()

        # 目录选择下拉框
        self.playlist_label = QLabel("目录:")
        self.playlist_label.setObjectName("playlistLabel")
        self.playlist_label.setStyleSheet("color: #9399b2;")
        source_row.addWidget(self.playlist_label)

        self.playlist_combo = QComboBox()
        self.playlist_combo.setObjectName("playlistCombo")
        self.playlist_combo.setFixedWidth(120)
        self.playlist_combo.currentIndexChanged.connect(self._on_playlist_selected)
        source_row.addWidget(self.playlist_combo)

        self.pl_count_label = QLabel("")
        self.pl_count_label.setObjectName("plCountLabel")
        source_row.addWidget(self.pl_count_label)

        cl.addLayout(source_row)
        cl.addSpacing(10)

        ir = QHBoxLayout()
        ir.setSpacing(16)
        self.cover_label = RoundCoverLabel(110, 14)
        self.cover_label.setObjectName("coverLabel")
        self.cover_label.setText("🎵")
        self.cover_label.setStyleSheet(_COVER_DEFAULT_STYLE)
        ir.addWidget(self.cover_label)

        ic = QVBoxLayout()
        ic.setSpacing(3)
        ic.setContentsMargins(0, 4, 0, 4)
        self.song_name_label = QLabel("未播放")
        self.song_name_label.setObjectName("songName")
        self.song_name_label.setWordWrap(True)
        self.song_name_label.setMaximumWidth(200)
        self.artist_label = QLabel("")
        self.artist_label.setObjectName("artistName")
        self.comment_label = QLabel("")
        self.comment_label.setObjectName("comment")
        self.comment_label.setWordWrap(True)
        self.comment_label.setMaximumWidth(200)
        self.comment_label.setMaximumHeight(40)
        ic.addWidget(self.song_name_label)
        ic.addWidget(self.artist_label)
        ic.addSpacing(4)
        ic.addWidget(self.comment_label)
        ic.addStretch()
        ir.addLayout(ic)
        ir.addStretch()
        cl.addLayout(ir)
        cl.addSpacing(10)

        self.lyric_widget = LyricWidget()
        cl.addWidget(self.lyric_widget)
        cl.addSpacing(8)

        self.progress_slider = QSlider(Qt.Orientation.Horizontal)
        self.progress_slider.setObjectName("progressSlider")
        self.progress_slider.setRange(0, 100)
        self.progress_slider.setFixedHeight(20)
        self.progress_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        cl.addWidget(self.progress_slider)

        tl = QHBoxLayout()
        tl.setContentsMargins(2, 0, 2, 0)
        self.current_time_label = QLabel("00:00")
        self.current_time_label.setObjectName("timeLabel")
        self.total_time_label = QLabel("00:00")
        self.total_time_label.setObjectName("timeLabel")
        tl.addWidget(self.current_time_label)
        tl.addStretch()
        tl.addWidget(self.total_time_label)
        cl.addLayout(tl)
        cl.addSpacing(10)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        ctrl.addStretch()

        self.random_btn = QPushButton()
        self.random_btn.setObjectName("randomBtn")
        self.random_btn.setFixedSize(44, 44)
        self.random_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.random_btn.setIcon(self._icon_random)
        self.random_btn.setIconSize(QSize(22, 22))
        self.random_btn.setToolTip("随机播放")
        self.random_btn.clicked.connect(self.random_play_requested.emit)

        self.play_btn = QPushButton()
        self.play_btn.setObjectName("playBtn")
        self.play_btn.setFixedSize(60, 60)
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.setIcon(self._icon_play)
        self.play_btn.setIconSize(QSize(28, 28))

        self.next_btn = QPushButton()
        self.next_btn.setObjectName("nextBtn")
        self.next_btn.setFixedSize(44, 44)
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.setIcon(self._icon_next)
        self.next_btn.setIconSize(QSize(22, 22))

        ctrl.addWidget(self.random_btn)
        ctrl.addWidget(self.play_btn)
        ctrl.addWidget(self.next_btn)
        ctrl.addStretch()
        cl.addLayout(ctrl)
        cl.addSpacing(12)

        vl = QHBoxLayout()
        vl.setSpacing(8)
        self.vol_icon = QLabel("🔊")
        self.vol_icon.setFixedWidth(20)
        self.vol_icon.setStyleSheet("font-size:12px;")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setObjectName("volumeSlider")
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(self.music_mgr.get_volume())
        self.volume_slider.setFixedHeight(16)
        self.volume_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.vol_value = QLabel(str(self.music_mgr.get_volume()))
        self.vol_value.setObjectName("volValue")
        self.vol_value.setFixedWidth(26)
        self.vol_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        vl.addWidget(self.vol_icon)
        vl.addWidget(self.volume_slider)
        vl.addWidget(self.vol_value)
        cl.addLayout(vl)
        cl.addSpacing(4)

        self.status_label = QLabel("")
        self.status_label.setObjectName("musicStatus")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.status_label)

        # 当前目录显示
        self.current_category_label = QLabel("")
        self.current_category_label.setObjectName("currentCategoryLabel")
        self.current_category_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.current_category_label.setStyleSheet("color: #89b4fa; font-size: 10px;")
        cl.addWidget(self.current_category_label)

        layout.addWidget(card)

        self._update_pl_count()

    def _connect_signals(self):
        self.play_btn.clicked.connect(self.music_mgr.toggle_play_pause)
        self.next_btn.clicked.connect(self._on_next)
        self.volume_slider.valueChanged.connect(self._on_volume_changed)
        self.progress_slider.sliderPressed.connect(lambda: setattr(self, '_is_slider_pressed', True))
        self.progress_slider.sliderReleased.connect(self._on_slider_released)

        self.music_mgr.song_changed.connect(self._on_song_changed)
        self.music_mgr.state_changed.connect(self._on_state_changed)
        self.music_mgr.progress_changed.connect(self._on_progress)
        self.music_mgr.error_occurred.connect(self._on_error)
        self.music_mgr.loading_state.connect(self._on_loading)
        self.music_mgr.cover_downloaded.connect(self._on_cover)
        self.music_mgr.song_skipped.connect(self._on_skipped)
        self.music_mgr.local_db.playlist_updated.connect(self._on_playlist_updated)
        self.music_mgr.source_changed.connect(self._on_source_changed)
        self.music_mgr.play_mode_changed.connect(self._on_play_mode_changed)

    def _on_source_btn_clicked(self):
        btn = self.sender()
        if not isinstance(btn, SourceButton):
            return

        action = btn.action_type
        
        # 播放列表按钮特殊处理：打开管理对话框而不是直接播放
        if action == "playlist":
            self.playlist_requested.emit()
            # 不改变按钮选中状态，保持当前播放源
            return

        # 其他按钮的原有逻辑
        for b in self._source_btns:
            if b is not btn:
                b.setChecked(False)
        btn.setChecked(True)

        if action == "api":
            self.api_mode_requested.emit()
        elif action == "database":
            self.database_mode_requested.emit()

    def set_active_source(self, source_type: str):
        for btn in self._source_btns:
            btn.setChecked(btn.action_type == source_type)

    def _on_next(self):
        self.status_label.setText("切换中...")
        self.status_label.setStyleSheet("color: #89b4fa; font-size: 10px;")
        self.music_mgr.next_song()

    def _on_volume_changed(self, v):
        self.music_mgr.set_volume_immediate(v)
        self.vol_value.setText(str(v))
        self.vol_icon.setText("🔇" if v == 0 else "🔈" if v < 30 else "🔉" if v < 70 else "🔊")
        self._pending_volume = v
        self._volume_save_timer.start()

    def _save_volume(self):
        if self._pending_volume >= 0:
            self.music_mgr.set_volume(self._pending_volume)

    def _on_slider_released(self):
        self._is_slider_pressed = False
        self.music_mgr.set_position(self.progress_slider.value())

    def _on_song_changed(self, info):
        self.song_name_label.setText(info.get("name", "未知歌曲"))
        artist = info.get("nickname", "") or info.get("artistsname", "")
        self.artist_label.setText(f"♪ {artist}" if artist else "")
        comment = info.get("content", "")
        self.comment_label.setText(f"「{truncate_text(comment, 50)}」" if comment else "")
        self.total_time_label.setText(info.get("duration", "00:00"))
        self.status_label.setText("")
        self.lyric_widget.set_lyrics(info.get("lyric", "") or info.get("lyrics", ""))
        self._cached_current_second = -1
        self._cached_total_ms = -1
        self.cover_label.clear_cover()
        self.cover_label.setStyleSheet(_COVER_DEFAULT_STYLE)
        self._update_pl_count()

    def _on_state_changed(self, state):
        self._is_playing = (state == "playing")
        self.play_btn.setIcon(self._icon_pause if self._is_playing else self._icon_play)

    def _on_progress(self, cur_ms, total_ms):
        self.lyric_widget.update_position(cur_ms)
        if self._is_slider_pressed or total_ms <= 0:
            return
        if total_ms != self._cached_total_ms:
            self._cached_total_ms = total_ms
            self.progress_slider.setMaximum(total_ms)
            self.total_time_label.setText(format_duration(total_ms))
        self.progress_slider.setValue(cur_ms)
        sec = cur_ms // 1000
        if sec != self._cached_current_second:
            self._cached_current_second = sec
            self.current_time_label.setText(format_duration(cur_ms))

    def _on_error(self, msg):
        self.status_label.setText(f"⚠ {msg}")
        self.status_label.setStyleSheet("color: #f38ba8; font-size: 10px;")

    def _on_loading(self, loading):
        if loading:
            self.loading_dot.setText("⏳")
            self.loading_dot.setStyleSheet("color: #89b4fa; font-size: 14px;")
            self.play_btn.setEnabled(False)
            self.next_btn.setEnabled(False)
            self.random_btn.setEnabled(False)
        else:
            self.loading_dot.setText("")
            self.play_btn.setEnabled(True)
            self.next_btn.setEnabled(True)
            self.random_btn.setEnabled(True)

    def _on_cover(self, data):
        try:
            img = QImage()
            img.loadFromData(data)
            if not img.isNull():
                self.cover_label.set_cover(QPixmap.fromImage(img))
                self.cover_label.setStyleSheet("")
        except Exception:
            pass

    def _on_skipped(self, name, reason):
        self.status_label.setText(f"跳过: {name} ({reason})")
        self.status_label.setStyleSheet("color: #f9e2af; font-size: 10px;")

    def _update_pl_count(self):
        count = self.music_mgr.local_db.playlist_count
        self.pl_count_label.setText(f"列表: {count}" if count > 0 else "")

    def _load_categories(self):
        """加载目录列表"""
        try:
            categories = self.music_mgr.local_db.get_all_categories()
            self.playlist_combo.clear()
            for cat in categories:
                cat_id = cat.get("id", 0)
                cat_name = cat.get("name", "未命名")
                count = self.music_mgr.local_db.playlist_count_by_category(cat_id)
                self.playlist_combo.addItem(f"{cat_name} ({count})")
                self.playlist_combo.setItemData(self.playlist_combo.count() - 1, cat_id)
        except Exception as e:
            from utils.logger import logger
            logger.error(f"加载目录列表失败: {e}")

    def _on_playlist_selected(self, index):
        """处理目录选择"""
        if index < 0:
            return
        cat_id = self.playlist_combo.itemData(index)
        if cat_id:
            cat_name = self.playlist_combo.currentText().split(' (')[0]
            self.current_category_label.setText(f"当前目录: {cat_name}")
            self.playlist_selected.emit(cat_id)

    def update_current_category(self, category_name):
        """更新当前目录显示"""
        if category_name:
            self.current_category_label.setText(f"当前目录: {category_name}")
        else:
            self.current_category_label.setText("")

    def _on_playlist_updated(self):
        """播放列表更新时的处理"""
        self._update_pl_count()
        self._load_categories()

    def _on_source_changed(self, source: str):
        """音乐源改变时更新按钮高亮"""
        self._update_source_buttons()

    def _on_play_mode_changed(self, mode: str):
        """播放模式改变时更新按钮高亮"""
        self._update_source_buttons()

    def _update_source_buttons(self):
        """根据当前播放源和播放模式更新按钮高亮状态"""
        source = self.music_mgr.music_source
        play_mode = self.music_mgr.play_mode

        for btn in self._source_btns:
            btn.setChecked(False)

        if source == MUSIC_SOURCE_API:
            self._btn_api.setChecked(True)
        elif source == MUSIC_SOURCE_LOCAL:
            if play_mode == PLAY_MODE_PLAYLIST:
                self._btn_pl.setChecked(True)
            else:
                self._btn_db.setChecked(True)
