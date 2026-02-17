"""音乐控制面板 - 歌词显示 + SVG风格按钮"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QFrame
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import (
    QPixmap, QFont, QImage, QPainter,
    QPainterPath, QBrush, QColor, QPen, QPolygonF, QIcon
)
from PyQt6.QtCore import QPointF, QRectF

from core.music_manager import MusicManager
from ui.lyric_widget import LyricWidget


class RoundCoverLabel(QLabel):
    """圆角封面图"""

    def __init__(self, size=120, radius=14, parent=None):
        super().__init__(parent)
        self._size = size
        self._radius = radius
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_cover(self, pixmap: QPixmap):
        if pixmap.isNull():
            return
        scaled = pixmap.scaled(
            self._size, self._size,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        x = (scaled.width() - self._size) // 2
        y = (scaled.height() - self._size) // 2
        cropped = scaled.copy(x, y, self._size, self._size)

        result = QPixmap(self._size, self._size)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self._size, self._size, self._radius, self._radius)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, cropped)
        painter.end()
        self.setPixmap(result)

    def clear_cover(self):
        self.clear()
        self.setText("🎵")


def create_play_icon(size=24, color="#1e1e2e"):
    """绘制播放三角形图标"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)

    margin = size * 0.22
    triangle = QPolygonF([
        QPointF(margin + size * 0.08, margin * 0.8),
        QPointF(size - margin * 0.8, size / 2),
        QPointF(margin + size * 0.08, size - margin * 0.8),
    ])
    painter.drawPolygon(triangle)
    painter.end()
    return QIcon(pixmap)


def create_pause_icon(size=24, color="#1e1e2e"):
    """绘制暂停双竖线图标"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)

    bar_w = size * 0.18
    margin_y = size * 0.22
    gap = size * 0.08
    h = size - margin_y * 2
    r = bar_w * 0.35

    left_x = size / 2 - gap - bar_w
    painter.drawRoundedRect(QRectF(left_x, margin_y, bar_w, h), r, r)

    right_x = size / 2 + gap
    painter.drawRoundedRect(QRectF(right_x, margin_y, bar_w, h), r, r)

    painter.end()
    return QIcon(pixmap)


def create_next_icon(size=20, color="#bac2de"):
    """绘制下一首图标（双三角+竖线）"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)

    m = size * 0.2
    mid_y = size / 2
    h = size - m * 2

    t1 = QPolygonF([
        QPointF(m, m),
        QPointF(size * 0.5, mid_y),
        QPointF(m, size - m),
    ])
    painter.drawPolygon(t1)

    t2 = QPolygonF([
        QPointF(size * 0.42, m),
        QPointF(size * 0.72, mid_y),
        QPointF(size * 0.42, size - m),
    ])
    painter.drawPolygon(t2)

    bar_w = size * 0.1
    painter.drawRoundedRect(
        QRectF(size * 0.75, m, bar_w, h),
        bar_w * 0.3, bar_w * 0.3
    )

    painter.end()
    return QIcon(pixmap)


class MusicWidget(QWidget):
    """音乐播放面板"""

    def __init__(self, music_manager: MusicManager, parent=None):
        super().__init__(parent)
        self.music_mgr = music_manager
        self.setObjectName("musicWidget")
        self._is_slider_pressed = False
        self._is_playing = False

        self._icon_play = create_play_icon(28, "#1e1e2e")
        self._icon_pause = create_pause_icon(28, "#1e1e2e")
        self._icon_next = create_next_icon(22, "#bac2de")

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 4, 16, 12)

        card = QFrame()
        card.setObjectName("musicCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(0)

        header = QHBoxLayout()
        icon_label = QLabel("🎵")
        icon_label.setStyleSheet("font-size: 18px;")
        title_label = QLabel("音乐")
        title_label.setObjectName("cardTitle")
        header.addWidget(icon_label)
        header.addSpacing(4)
        header.addWidget(title_label)
        header.addStretch()
        self.loading_dot = QLabel("")
        self.loading_dot.setObjectName("loadingDot")
        header.addWidget(self.loading_dot)
        card_layout.addLayout(header)

        card_layout.addSpacing(12)

        info_row = QHBoxLayout()
        info_row.setSpacing(16)

        self.cover_label = RoundCoverLabel(size=110, radius=14)
        self.cover_label.setObjectName("coverLabel")
        self.cover_label.setText("🎵")
        self.cover_label.setStyleSheet("""
            QLabel#coverLabel {
                background-color: #252536;
                border-radius: 14px;
                font-size: 32px;
                color: #45475a;
            }
        """)
        info_row.addWidget(self.cover_label)

        info_col = QVBoxLayout()
        info_col.setSpacing(3)
        info_col.setContentsMargins(0, 4, 0, 4)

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

        info_col.addWidget(self.song_name_label)
        info_col.addWidget(self.artist_label)
        info_col.addSpacing(4)
        info_col.addWidget(self.comment_label)
        info_col.addStretch()

        info_row.addLayout(info_col)
        info_row.addStretch()
        card_layout.addLayout(info_row)

        card_layout.addSpacing(10)

        self.lyric_widget = LyricWidget()
        card_layout.addWidget(self.lyric_widget)

        card_layout.addSpacing(8)

        self.progress_slider = QSlider(Qt.Orientation.Horizontal)
        self.progress_slider.setObjectName("progressSlider")
        self.progress_slider.setRange(0, 100)
        self.progress_slider.setValue(0)
        self.progress_slider.setFixedHeight(20)
        self.progress_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        card_layout.addWidget(self.progress_slider)

        time_layout = QHBoxLayout()
        time_layout.setContentsMargins(2, 0, 2, 0)
        self.current_time_label = QLabel("00:00")
        self.current_time_label.setObjectName("timeLabel")
        self.total_time_label = QLabel("00:00")
        self.total_time_label.setObjectName("timeLabel")
        time_layout.addWidget(self.current_time_label)
        time_layout.addStretch()
        time_layout.addWidget(self.total_time_label)
        card_layout.addLayout(time_layout)

        card_layout.addSpacing(10)

        ctrl_layout = QHBoxLayout()
        ctrl_layout.setSpacing(0)
        ctrl_layout.addStretch()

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

        ctrl_layout.addWidget(self.play_btn)
        ctrl_layout.addSpacing(24)
        ctrl_layout.addWidget(self.next_btn)
        ctrl_layout.addStretch()
        card_layout.addLayout(ctrl_layout)

        card_layout.addSpacing(12)

        vol_layout = QHBoxLayout()
        vol_layout.setSpacing(8)

        self.vol_icon = QLabel("🔊")
        self.vol_icon.setFixedWidth(20)
        self.vol_icon.setStyleSheet("font-size: 12px;")

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setObjectName("volumeSlider")
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(self.music_mgr.get_volume())
        self.volume_slider.setFixedHeight(16)
        self.volume_slider.setCursor(Qt.CursorShape.PointingHandCursor)

        self.vol_value = QLabel(f"{self.music_mgr.get_volume()}")
        self.vol_value.setObjectName("volValue")
        self.vol_value.setFixedWidth(26)
        self.vol_value.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        vol_layout.addWidget(self.vol_icon)
        vol_layout.addWidget(self.volume_slider)
        vol_layout.addWidget(self.vol_value)
        card_layout.addLayout(vol_layout)

        card_layout.addSpacing(4)
        self.status_label = QLabel("")
        self.status_label.setObjectName("musicStatus")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self.status_label)

        layout.addWidget(card)

    def _connect_signals(self):
        self.play_btn.clicked.connect(self._on_play_clicked)
        self.next_btn.clicked.connect(self._on_next_clicked)
        self.volume_slider.valueChanged.connect(self._on_volume_changed)
        self.progress_slider.sliderPressed.connect(
            lambda: setattr(self, '_is_slider_pressed', True)
        )
        self.progress_slider.sliderReleased.connect(self._on_slider_released)

        self.music_mgr.song_changed.connect(self._on_song_changed)
        self.music_mgr.state_changed.connect(self._on_state_changed)
        self.music_mgr.progress_changed.connect(self._on_progress_changed)
        self.music_mgr.error_occurred.connect(self._on_error)
        self.music_mgr.loading_state.connect(self._on_loading)
        self.music_mgr.cover_downloaded.connect(self._on_cover_downloaded)
        self.music_mgr.song_skipped.connect(self._on_song_skipped)

    def _on_play_clicked(self):
        self.music_mgr.toggle_play_pause()

    def _on_next_clicked(self):
        self.status_label.setText("切换中...")
        self.status_label.setStyleSheet("color: #89b4fa; font-size: 10px;")
        self.music_mgr.next_song()

    def _on_volume_changed(self, value):
        self.music_mgr.set_volume(value)
        self.vol_value.setText(str(value))
        if value == 0:
            self.vol_icon.setText("🔇")
        elif value < 30:
            self.vol_icon.setText("🔈")
        elif value < 70:
            self.vol_icon.setText("🔉")
        else:
            self.vol_icon.setText("🔊")

    def _on_slider_released(self):
        self._is_slider_pressed = False
        self.music_mgr.set_position(self.progress_slider.value())

    def _on_song_changed(self, info: dict):
        name = info.get("name", "未知歌曲")
        artist = info.get("nickname", "") or info.get("artistsname", "")
        comment = info.get("content", "")
        duration = info.get("duration", "00:00")

        lyric = info.get("lyric", "") or info.get("lyrics", "")

        self.song_name_label.setText(name)
        self.artist_label.setText(f"♪ {artist}" if artist else "")

        if comment:
            txt = comment if len(comment) < 50 else comment[:47] + "..."
            self.comment_label.setText(f'「{txt}」')
        else:
            self.comment_label.setText("")

        self.total_time_label.setText(duration)
        self.status_label.setText("")

        self.lyric_widget.set_lyrics(lyric)

        self.cover_label.clear_cover()
        self.cover_label.setStyleSheet("""
            QLabel#coverLabel {
                background-color: #252536;
                border-radius: 14px;
                font-size: 32px;
                color: #45475a;
            }
        """)

    def _on_state_changed(self, state: str):
        self._is_playing = (state == "playing")
        if self._is_playing:
            self.play_btn.setIcon(self._icon_pause)
        else:
            self.play_btn.setIcon(self._icon_play)

    def _on_progress_changed(self, current_ms: int, total_ms: int):
        if not self._is_slider_pressed and total_ms > 0:
            self.progress_slider.setMaximum(total_ms)
            self.progress_slider.setValue(current_ms)
            self.current_time_label.setText(self._fmt(current_ms))
            self.total_time_label.setText(self._fmt(total_ms))

        self.lyric_widget.update_position(current_ms)

    def _on_error(self, msg: str):
        self.status_label.setText(f"⚠ {msg}")
        self.status_label.setStyleSheet("color: #f38ba8; font-size: 10px;")

    def _on_loading(self, loading: bool):
        if loading:
            self.loading_dot.setText("⟳")
            self.loading_dot.setStyleSheet("color: #89b4fa; font-size: 14px;")
            self.play_btn.setEnabled(False)
            self.next_btn.setEnabled(False)
        else:
            self.loading_dot.setText("")
            self.play_btn.setEnabled(True)
            self.next_btn.setEnabled(True)

    def _on_cover_downloaded(self, data: bytes):
        try:
            image = QImage()
            image.loadFromData(data)
            if not image.isNull():
                pixmap = QPixmap.fromImage(image)
                self.cover_label.set_cover(pixmap)
                self.cover_label.setStyleSheet("")
        except Exception:
            pass

    def _on_song_skipped(self, name: str, reason: str):
        """会员歌曲跳过时快速闪过提示"""
        self.status_label.setText(f"跳过: {name} ({reason})")
        self.status_label.setStyleSheet("color: #f9e2af; font-size: 10px;")

    @staticmethod
    def _fmt(ms: int) -> str:
        if ms <= 0:
            return "00:00"
        s = ms // 1000
        return f"{s // 60:02d}:{s % 60:02d}"
