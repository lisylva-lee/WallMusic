"""配置管理 - 防抖写盘"""

import json
import os
import copy
from PyQt6.QtCore import QTimer

from utils.logger import logger
from utils.constants import (
    DEFAULT_WALLPAPER_API, DEFAULT_MUSIC_API,
    DEFAULT_WALLPAPER_INTERVAL, DEFAULT_VOLUME,
    CONFIG_PATH, CONFIG_SAVE_DELAY_MS,
    MUSIC_SOURCE_API, LOCAL_DB_PATH
)


class ConfigManager:
    """配置管理器 - 单例 + 防抖写盘"""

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
            "theme": "dark"
        }
    }

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config_path: str = CONFIG_PATH):
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        self.config_path = config_path
        self._config = {}
        self._dirty = False

        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._do_save)

        self.load()

    def load(self) -> dict:
        try:
            if os.path.exists(self.config_path):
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
        """防抖保存 - 多次 set 只写一次盘"""
        self._dirty = True
        if not self._save_timer.isActive():
            self._save_timer.start(CONFIG_SAVE_DELAY_MS)

    def flush(self):
        """立即写盘（退出时调用）"""
        if self._dirty:
            self._save_timer.stop()
            self._do_save()

    def _do_save(self):
        if not self._dirty and os.path.exists(self.config_path):
            return
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, ensure_ascii=False, indent=4)
            self._dirty = False
            logger.debug("配置已保存")
        except IOError as e:
            logger.error(f"配置保存失败: {e}")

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
