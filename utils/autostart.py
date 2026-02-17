import sys
import os
import winreg

from utils.constants import AUTOSTART_REG_KEY, AUTOSTART_REG_NAME
from utils.logger import logger


class AutoStartManager:
    @staticmethod
    def get_app_path() -> str:
        if getattr(sys, 'frozen', False):
            return f'"{sys.executable}"'
        else:
            return f'"{sys.executable}" "{os.path.abspath("main.py")}"'

    @staticmethod
    def is_enabled() -> bool:
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_KEY,
                0,
                winreg.KEY_READ
            )
            try:
                value, _ = winreg.QueryValueEx(key, AUTOSTART_REG_NAME)
                winreg.CloseKey(key)
                return bool(value)
            except FileNotFoundError:
                winreg.CloseKey(key)
                return False
        except WindowsError as e:
            logger.error(f"读取开机启动状态失败: {e}")
            return False

    @staticmethod
    def enable():
        try:
            app_path = AutoStartManager.get_app_path()
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_KEY,
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.SetValueEx(
                key,
                AUTOSTART_REG_NAME,
                0,
                winreg.REG_SZ,
                app_path
            )
            winreg.CloseKey(key)
            logger.info(f"开机启动已启用: {app_path}")
            return True
        except WindowsError as e:
            logger.error(f"设置开机启动失败: {e}")
            return False

    @staticmethod
    def disable():
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_KEY,
                0,
                winreg.KEY_SET_VALUE
            )
            try:
                winreg.DeleteValue(key, AUTOSTART_REG_NAME)
            except FileNotFoundError:
                pass
            winreg.CloseKey(key)
            logger.info("开机启动已禁用")
            return True
        except WindowsError as e:
            logger.error(f"禁用开机启动失败: {e}")
            return False

    @staticmethod
    def set_enabled(enabled: bool) -> bool:
        if enabled:
            return AutoStartManager.enable()
        else:
            return AutoStartManager.disable()
