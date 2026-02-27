"""[#19] 日志模块 - 基于项目根目录的绝对路径"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from utils.constants import LOG_MAX_BYTES, LOG_BACKUP_COUNT


def _get_log_dir() -> str:
    """[#19] 基于项目根目录计算日志路径，不依赖 CWD"""
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "logs")


def setup_logger(name: str = "WallMusic") -> logging.Logger:
    log_dir = _get_log_dir()
    os.makedirs(log_dir, exist_ok=True)

    _logger = logging.getLogger(name)
    _logger.setLevel(logging.DEBUG)

    if _logger.handlers:
        return _logger

    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)s - %(message)s", datefmt="%H:%M:%S"
    ))
    _logger.addHandler(ch)

    log_file = os.path.join(log_dir, "wallmusic.log")
    fh = RotatingFileHandler(
        log_file,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)s [%(module)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    _logger.addHandler(fh)

    return _logger


logger = setup_logger()
