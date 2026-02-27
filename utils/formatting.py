"""[#21] 通用格式化工具"""


def format_duration(ms: int) -> str:
    """毫秒 → MM:SS"""
    if ms <= 0:
        return "00:00"
    s = ms // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


def format_countdown(seconds: int) -> str:
    """秒 → MM:SS 倒计时"""
    if seconds <= 0:
        return ""
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def truncate_text(text: str, max_len: int = 50, suffix: str = "...") -> str:
    """截断文本"""
    if not text or len(text) <= max_len:
        return text
    return text[:max_len - len(suffix)] + suffix
