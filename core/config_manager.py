"""配置管理 - 原子写入 + 临时文件清理 + 批量设置"""

import json
import os
import copy
import tempfile
import time as _time
from urllib.parse import urlparse
from PyQt6.QtCore import QTimer

from utils.logger import logger
from utils.constants import (
    DEFAULT_WALLPAPER_API, DEFAULT_MUSIC_API,
    DEFAULT_WALLPAPER_INTERVAL, DEFAULT_VOLUME,
    CONFIG_PATH, CONFIG_SAVE_DELAY_MS,
    MUSIC_SOURCE_API, LOCAL_DB_PATH,
    ALLOWED_URL_SCHEMES, MAX_CONFIG_FILE_SIZE,
)


class ConfigManager:
    _instance = None

    DEFAULTS = {
        "wallpaper": {
            "api_url": DEFAULT_WALLPAPER_API,
            "interval_minutes": DEFAULT_WALLPAPER_INTERVAL,
            "enabled": True,
            "auto_change": True,
            "save_path": "./wallpapers/"
        },
        "music": {
            "api_url": DEFAULT_MUSIC_API,
            "volume": DEFAULT_VOLUME,
            "category": "榜单随机歌曲",
            "auto_play": False,
            "source": MUSIC_SOURCE_API,
            "local_db_path": LOCAL_DB_PATH,
            "alist_base_url": ""
        },
        "app": {
            "minimize_to_tray": True,
            "start_minimized": False,
            "auto_start": False,
            "theme": "dark",
            "_tray_hint_shown": False
        }
    }

    _URL_KEYS = frozenset({"wallpaper.api_url", "music.api_url", "music.alist_base_url"})

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config_path: str = CONFIG_PATH):
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        self.config_path = config_path
        self._config: dict = {}
        self._dirty = False

        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._do_save)

        self.load()

    def load(self) -> dict:
        try:
            if os.path.exists(self.config_path):
                file_size = os.path.getsize(self.config_path)
                if file_size > MAX_CONFIG_FILE_SIZE:
                    logger.error(f"配置文件过大 ({file_size} bytes)")
                    self._config = copy.deepcopy(self.DEFAULTS)
                    self._do_save()
                    return self._config

                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self._config = json.load(f)
                self._merge_defaults(self._config, self.DEFAULTS)
                logger.info(f"配置加载成功: {self.config_path}")
            else:
                self._config = copy.deepcopy(self.DEFAULTS)
                self._do_save()
                logger.info(f"已创建默认配置: {self.config_path}")
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"配置加载失败: {e}")
            self._config = copy.deepcopy(self.DEFAULTS)
            self._do_save()
        return self._config

    def save(self):
        self._dirty = True
        if not self._save_timer.isActive():
            self._save_timer.start(CONFIG_SAVE_DELAY_MS)

    def flush(self):
        if self._dirty:
            self._save_timer.stop()
            self._do_save()

    def _do_save(self):
        if not self._dirty and os.path.exists(self.config_path):
            return
        try:
            config_dir = os.path.dirname(os.path.abspath(self.config_path)) or '.'
            self._cleanup_stale_tmp(config_dir)

            fd, tmp_path = tempfile.mkstemp(suffix='.tmp', prefix='config_', dir=config_dir)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(self._config, f, ensure_ascii=False, indent=4)
                os.replace(tmp_path, self.config_path)
                self._dirty = False
            except Exception:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        except IOError as e:
            logger.error(f"配置保存失败: {e}")

    @staticmethod
    def _cleanup_stale_tmp(directory: str):
        """[#4] 清理超过 1 小时的残留 tmp 文件"""
        cutoff = _time.time() - 3600
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if (entry.name.startswith("config_")
                            and entry.name.endswith(".tmp")
                            and entry.is_file()
                            and entry.stat().st_mtime < cutoff):
                        try:
                            os.unlink(entry.path)
                        except OSError:
                            pass
        except OSError:
            pass

    def get(self, key_path: str, default=None):
        keys = key_path.split('.')
        value = self._config
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default

    def set(self, key_path: str, value):
        if key_path in self._URL_KEYS and value:
            if not self._validate_url(value):
                logger.warning(f"拒绝设置不合法 URL: {key_path}={value}")
                return
        keys = key_path.split('.')
        config = self._config
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        old = config.get(keys[-1])
        if old == value:
            return
        config[keys[-1]] = value
        self.save()

    def set_many(self, updates: dict):
        """[#15] 批量设置 — 只触发一次防抖保存"""
        changed = False
        for key_path, value in updates.items():
            if key_path in self._URL_KEYS and value:
                if not self._validate_url(value):
                    continue
            keys = key_path.split('.')
            config = self._config
            for key in keys[:-1]:
                if key not in config:
                    config[key] = {}
                config = config[key]
            old = config.get(keys[-1])
            if old != value:
                config[keys[-1]] = value
                changed = True
        if changed:
            self.save()

    @staticmethod
    def _validate_url(url: str) -> bool:
        if not url:
            return True
        try:
            parsed = urlparse(url)
            return parsed.scheme in ALLOWED_URL_SCHEMES and bool(parsed.netloc)
        except Exception:
            return False

    def get_all(self) -> dict:
        return copy.deepcopy(self._config)

    def reset(self):
        self._config = copy.deepcopy(self.DEFAULTS)
        self._dirty = True
        self._do_save()
        logger.info("配置已重置")

    def _merge_defaults(self, config: dict, defaults: dict):
        for key, value in defaults.items():
            if key not in config:
                config[key] = copy.deepcopy(value)
            elif isinstance(value, dict) and isinstance(config.get(key), dict):
                self._merge_defaults(config[key], value)
