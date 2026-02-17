"""歌词显示 - 仅变化时重绘"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt

from core.lyric_parser import LyricParser, LyricLine
from typing import List

_STYLE_HIGHLIGHT = (
    "QLabel#lyricLine {"
    "  color: #89b4fa; font-size: 13px; font-weight: bold; background: transparent;"
    "}"
)
_STYLE_NEAR = (
    "QLabel#lyricLine {"
    "  color: #a6adc8; font-size: 11px; font-weight: normal; background: transparent;"
    "}"
)
_STYLE_DIM = (
    "QLabel#lyricLine {"
    "  color: #585b70; font-size: 11px; font-weight: normal; background: transparent;"
    "}"
)
_STYLE_EMPTY = (
    "QLabel#lyricLine {"
    "  color: #45475a; font-size: 11px; font-weight: normal; background: transparent;"
    "}"
)


class LyricWidget(QWidget):
    """歌词面板 - 4行显示 + 当前行高亮"""

    DISPLAY_LINES = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("lyricWidget")

        self._lyrics: List[LyricLine] = []
        self._current_index = -1
        self._line_labels: List[QLabel] = []

        self._cached_texts: List[str] = [""] * self.DISPLAY_LINES
        self._cached_styles: List[str] = [""] * self.DISPLAY_LINES

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(3)

        for i in range(self.DISPLAY_LINES):
            label = QLabel("")
            label.setObjectName("lyricLine")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            label.setFixedHeight(22)
            label.setStyleSheet(_STYLE_EMPTY)
            self._line_labels.append(label)
            layout.addWidget(label)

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

        new_index = LyricParser.find_current_index(self._lyrics, position_ms)
        if new_index != self._current_index:
            self._current_index = new_index
            self._render_lines(new_index)

    def clear(self):
        self._lyrics = []
        self._current_index = -1
        self._clear_display()

    def _render_lines(self, current_index: int):
        start, end = LyricParser.get_display_range(
            self._lyrics, current_index, self.DISPLAY_LINES
        )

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

    def _set_line(self, index: int, text: str, style: str):
        """仅在内容变化时更新UI（脏标记优化）"""
        if self._cached_texts[index] != text:
            self._cached_texts[index] = text
            self._line_labels[index].setText(text)

        if self._cached_styles[index] != style:
            self._cached_styles[index] = style
            self._line_labels[index].setStyleSheet(style)

    def _clear_display(self):
        for i in range(self.DISPLAY_LINES):
            self._set_line(i, "", _STYLE_EMPTY)
