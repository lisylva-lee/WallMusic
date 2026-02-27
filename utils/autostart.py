"""[#17 #18] 开机自启管理 - 平台检测 + context manager"""

import sys
import os
import platform

from utils.constants import AUTOSTART_REG_KEY, AUTOSTART_REG_NAME
from utils.logger import logger

_IS_WINDOWS = platform.system() == "Windows"


class AutoStartManager:

    @staticmethod
    def get_app_path() -> str:
        if getattr(sys, 'frozen', False):
            return f'"{sys.executable}"'
        else:
            return f'"{sys.executable}" "{os.path.abspath("main.py")}"'

    @staticmethod
    def is_enabled() -> bool:
        """[#17] 非 Windows 平台直接返回 False"""
        if not _IS_WINDOWS:
            return False
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_KEY,
                0,
                winreg.KEY_READ,
            ) as key:
                try:
                    value, _ = winreg.QueryValueEx(key, AUTOSTART_REG_NAME)
                    if value and os.path.exists(value.strip('"').split('"')[0]):
                        return True
                    return bool(value)
                except FileNotFoundError:
                    return False
        except Exception as e:
            logger.error(f"读取开机启动状态失败: {e}")
            return False

    @staticmethod
    def enable() -> bool:
        if not _IS_WINDOWS:
            logger.warning("开机自启仅支持 Windows")
            return False
        try:
            import winreg
            app_path = AutoStartManager.get_app_path()
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_KEY,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.SetValueEx(key, AUTOSTART_REG_NAME, 0, winreg.REG_SZ, app_path)
            logger.info(f"开机启动已启用: {app_path}")
            return True
        except Exception as e:
            logger.error(f"设置开机启动失败: {e}")
            return False

    @staticmethod
    def disable() -> bool:
        if not _IS_WINDOWS:
            return True
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_KEY,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                try:
                    winreg.DeleteValue(key, AUTOSTART_REG_NAME)
                except FileNotFoundError:
                    pass
            logger.info("开机启动已禁用")
            return True
        except Exception as e:
            logger.error(f"禁用开机启动失败: {e}")
            return False

    @staticmethod
    def set_enabled(enabled: bool) -> bool:
        return AutoStartManager.enable() if enabled else AutoStartManager.disable()
