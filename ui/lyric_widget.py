"""歌词显示 - [#10] QPalette + QFont 替代 setStyleSheet"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor, QPalette

from core.lyric_parser import LyricParser, LyricLine
from typing import List

_FONT_HIGHLIGHT = QFont("Microsoft YaHei", 13)
_FONT_HIGHLIGHT.setBold(True)
_FONT_NORMAL = QFont("Microsoft YaHei", 11)

_STYLE_HIGHLIGHT = (QColor("#89b4fa"), _FONT_HIGHLIGHT)
_STYLE_NEAR = (QColor("#a6adc8"), _FONT_NORMAL)
_STYLE_DIM = (QColor("#585b70"), _FONT_NORMAL)
_STYLE_EMPTY = (QColor("#45475a"), _FONT_NORMAL)


class LyricWidget(QWidget):
    DISPLAY_LINES = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("lyricWidget")
        self._lyrics: List[LyricLine] = []
        self._current_index = -1
        self._line_labels: List[QLabel] = []
        self._cached_states: List[tuple] = [("", 0, False)] * self.DISPLAY_LINES
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(3)

        for _ in range(self.DISPLAY_LINES):
            label = QLabel("")
            label.setObjectName("lyricLine")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            label.setFixedHeight(22)
            self._apply_style(label, _STYLE_EMPTY)
            self._line_labels.append(label)
            layout.addWidget(label)

    @staticmethod
    def _apply_style(label: QLabel, style: tuple):
        """[#10] QPalette + setFont 比 setStyleSheet 快 ~20x"""
        color, font = style
        pal = label.palette()
        pal.setColor(QPalette.ColorRole.WindowText, color)
        label.setPalette(pal)
        label.setFont(font)

    def set_lyrics(self, lrc_text: str):
        self._lyrics = LyricParser.parse(lrc_text)
        self._current_index = -1
        if self._lyrics:
            self._render_lines(-1)
        else:
            self._clear_display()
            self._set_line(1, "暂无歌词", _STYLE_DIM)

    def update_position(self, position_ms: int):
        if not self._lyrics:
            return
        idx = LyricParser.find_current_index(self._lyrics, position_ms)
        if idx != self._current_index:
            self._current_index = idx
            self._render_lines(idx)

    def clear(self):
        self._lyrics = []
        self._current_index = -1
        self._clear_display()

    def _render_lines(self, current_index: int):
        start, end = LyricParser.get_display_range(self._lyrics, current_index, self.DISPLAY_LINES)
        for i in range(self.DISPLAY_LINES):
            lyric_idx = start + i
            if lyric_idx < end and lyric_idx < len(self._lyrics):
                text = self._lyrics[lyric_idx].text
                if lyric_idx == current_index:
                    style = _STYLE_HIGHLIGHT
                else:
                    dist = abs(lyric_idx - current_index) if current_index >= 0 else i
                    style = _STYLE_NEAR if dist <= 1 else _STYLE_DIM
            else:
                text = ""
                style = _STYLE_EMPTY
            self._set_line(i, text, style)

    def _set_line(self, index: int, text: str, style: tuple):
        color, font = style
        new_state = (text, color.rgb(), font.bold())
        if self._cached_states[index] != new_state:
            self._cached_states[index] = new_state
            label = self._line_labels[index]
            if label.text() != text:
                label.setText(text)
            self._apply_style(label, style)

    def _clear_display(self):
        for i in range(self.DISPLAY_LINES):
            self._set_line(i, "", _STYLE_EMPTY)
