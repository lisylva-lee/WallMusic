"""LRC歌词解析器 - 支持本地复杂格式"""

import re
from typing import List, Tuple


class LyricLine:
    __slots__ = ('time_ms', 'text')

    def __init__(self, time_ms: int, text: str):
        self.time_ms = time_ms
        self.text = text


class LyricParser:
    """增强版歌词解析器 - 支持本地常见垃圾行"""

    TIME_RE = re.compile(r'\[(\d+):(\d{1,2})\.(\d{1,3})\]')

    FILTER_KEYWORDS = {
        "作词", "作曲", "编曲", "混音", "母带", "录音", "制作人",
        "词 ", "曲 ", "主唱 ", "by ", "/~", "BEYOND", "再见理想",
        "词:", "曲:", "主唱:", "by:", "词曲", "编词",
        "PRODUCER", "ARRANGEMENT", "ENGINEER", "STUDIO",
        "GUITAR", "STRINGS", "MASTER", "ASSISTANCE",
        "配唱", "吉他", "弦乐", "和声", "制作协力",
        "RECORDING", "MIXING", "VOCAL",
    }

    @staticmethod
    def normalize_lyrics(raw: str) -> str:
        if not raw:
            return ""
        text = raw
        text = text.replace('\\n', '\n')
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        lines = text.split('\n')
        cleaned = []
        for line in lines:
            line = line.strip()
            while line.startswith(':') or line.startswith('：'):
                line = line[1:].strip()
            if line:
                cleaned.append(line)
        return '\n'.join(cleaned)

    @staticmethod
    def parse(text: str) -> List[LyricLine]:
        if not text:
            return []

        normalized = LyricParser.normalize_lyrics(text)
        if not normalized:
            return []

        lines = normalized.split('\n')
        result = []

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if any(kw in line for kw in LyricParser.FILTER_KEYWORDS):
                continue

            matches = list(LyricParser.TIME_RE.finditer(line))
            if not matches:
                continue

            clean_text = LyricParser.TIME_RE.sub("", line).strip()
            if not clean_text:
                continue

            for m in matches:
                minutes = int(m.group(1))
                seconds = int(m.group(2))
                millis = int(m.group(3))
                if len(m.group(3)) == 2:
                    millis *= 10
                elif len(m.group(3)) == 1:
                    millis *= 100

                time_ms = (minutes * 60 + seconds) * 1000 + millis
                result.append(LyricLine(time_ms, clean_text))

        result.sort(key=lambda x: x.time_ms)

        seen = set()
        deduped = []
        for item in result:
            key = (item.time_ms, item.text)
            if key not in seen:
                seen.add(key)
                deduped.append(item)

        return deduped

    @staticmethod
    def find_current_index(lyrics: List[LyricLine], position_ms: int) -> int:
        if not lyrics:
            return -1
        lo, hi = 0, len(lyrics)
        while lo < hi:
            mid = (lo + hi) // 2
            if lyrics[mid].time_ms <= position_ms:
                lo = mid + 1
            else:
                hi = mid
        return lo - 1

    @staticmethod
    def get_display_range(
        lyrics: List[LyricLine],
        current_index: int,
        display_lines: int = 4
    ) -> Tuple[int, int]:
        total = len(lyrics)
        if total == 0 or current_index < 0:
            return (0, min(display_lines, total))
        start = max(0, current_index - 1)
        end = start + display_lines
        if end > total:
            end = total
            start = max(0, end - display_lines)
        return (start, end)
