"""壁纸管理 - [#2]QMutexLocker + [#32]路径安全 + Worker复用"""

import ctypes
import os
import time
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, QThread, QMutex, QMutexLocker

from core.config_manager import ConfigManager
from core.api_client import APIClient
from utils.logger import logger
from utils.constants import MAX_WALLPAPER_FILES, WORKER_TIMEOUT_MS, WALLPAPER_CLEANUP_INTERVAL_MS


class WallpaperWorker(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    SPI_SETDESKWALLPAPER = 0x0014
    SPIF_UPDATEINIFILE = 0x01
    SPIF_SENDWININICHANGE = 0x02

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api_client = None
        self._api_url = ""
        self._save_path = ""
        self._cancelled = False

    def setup(self, api_client, api_url, save_path):
        self._api_client = api_client
        self._api_url = api_url
        self._save_path = save_path
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    @staticmethod
    def _is_safe_path(path: str, base_dir: str) -> bool:
        """[#32] 防止路径穿越攻击"""
        try:
            abs_path = os.path.abspath(path)
            abs_base = os.path.abspath(base_dir)
            return os.path.commonpath([abs_path, abs_base]) == abs_base
        except (ValueError, OSError):
            return False

    def run(self):
        try:
            if self._cancelled:
                return

            data = self._api_client.fetch_wallpaper(self._api_url)
            if not data or self._cancelled:
                if not self._cancelled:
                    self.error.emit("壁纸数据为空")
                return

            save_path = self._save_path
            if not self._is_safe_path(save_path, "."):
                self.error.emit("非法保存路径")
                return

            os.makedirs(save_path, exist_ok=True)

            ts = int(time.time())
            filename = f"wp_{ts}.jpg"
            filepath = os.path.abspath(os.path.join(save_path, filename))
            current_path = os.path.abspath(os.path.join(save_path, "current.jpg"))

            if not self._is_safe_path(filepath, save_path):
                self.error.emit("非法文件路径")
                return

            with open(current_path, 'wb') as f:
                f.write(data)

            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                os.link(current_path, filepath)
            except OSError:
                import shutil
                shutil.copy2(current_path, filepath)

            del data

            if self._cancelled:
                return

            result = ctypes.windll.user32.SystemParametersInfoW(
                self.SPI_SETDESKWALLPAPER, 0, current_path,
                self.SPIF_UPDATEINIFILE | self.SPIF_SENDWININICHANGE
            )

            if result:
                logger.info(f"壁纸已设置: {filepath}")
                self.finished.emit(current_path)
            else:
                self.error.emit("Windows API设置壁纸失败")

        except Exception as e:
            if not self._cancelled:
                logger.error(f"壁纸更换失败: {e}")
                self.error.emit(str(e))


class WallpaperManager(QObject):
    wallpaper_changed = pyqtSignal(str)
    wallpaper_error = pyqtSignal(str)
    countdown_update = pyqtSignal(int)
    auto_change_toggled = pyqtSignal(bool)

    def __init__(self, config_manager: ConfigManager, api_client: APIClient):
        super().__init__()
        self.config = config_manager
        self.api = api_client

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.change_now)

        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._tick)
        self._remaining = 0

        self._worker = WallpaperWorker(self)
        self._changing = False
        self._mutex = QMutex()

        self._cleanup_timer = QTimer(self)
        self._cleanup_timer.timeout.connect(self._cleanup)
        self._cleanup_timer.start(WALLPAPER_CLEANUP_INTERVAL_MS)

    def start(self):
        self.change_now()
        if self.config.get("wallpaper.auto_change", True):
            self._start_auto()

    def _start_auto(self):
        mins = self.config.get("wallpaper.interval_minutes", 30)
        self._timer.start(mins * 60_000)
        self._remaining = mins * 60
        self._countdown_timer.start(1000)
        logger.info(f"壁纸自动更换，间隔 {mins} 分钟")

    def _stop_auto(self):
        self._timer.stop()
        self._countdown_timer.stop()
        self._remaining = 0
        self.countdown_update.emit(0)

    def stop(self):
        self._stop_auto()
        self._cleanup_timer.stop()
        self._stop_worker(self._worker)

    @staticmethod
    def _stop_worker(worker):
        if worker is None or not worker.isRunning():
            return
        worker.cancel()
        worker.quit()
        worker.wait(WORKER_TIMEOUT_MS)

    def set_auto_change(self, enabled: bool):
        self.config.set("wallpaper.auto_change", enabled)
        if enabled:
            self._start_auto()
        else:
            self._stop_auto()
        self.auto_change_toggled.emit(enabled)

    @property
    def is_auto_change(self) -> bool:
        return self.config.get("wallpaper.auto_change", True)

    def change_now(self):
        locker = QMutexLocker(self._mutex)
        if self._changing:
            return
        self._changing = True
        del locker

        self._stop_worker(self._worker)

        self._worker.setup(
            self.api,
            self.config.get("wallpaper.api_url"),
            self.config.get("wallpaper.save_path", "./wallpapers/")
        )
        self._worker.finished.connect(self._on_ok)
        self._worker.error.connect(self._on_err)
        self._worker.start()

    def _on_ok(self, path: str):
        locker = QMutexLocker(self._mutex)
        self._changing = False
        del locker

        try:
            self._worker.finished.disconnect()
            self._worker.error.disconnect()
        except (TypeError, RuntimeError):
            pass

        if self._timer.isActive():
            self._remaining = self.config.get("wallpaper.interval_minutes", 30) * 60

        self.wallpaper_changed.emit(path)

    def _on_err(self, msg: str):
        locker = QMutexLocker(self._mutex)
        self._changing = False
        del locker

        try:
            self._worker.finished.disconnect()
            self._worker.error.disconnect()
        except (TypeError, RuntimeError):
            pass

        self.wallpaper_error.emit(msg)

    def _tick(self):
        if self._remaining > 0:
            self._remaining -= 1
        self.countdown_update.emit(self._remaining)

    def update_interval(self, minutes: int):
        self.config.set("wallpaper.interval_minutes", minutes)
        if self._timer.isActive():
            self._stop_auto()
            self._start_auto()

    @property
    def is_running(self) -> bool:
        return self._timer.isActive()

    def _cleanup(self):
        try:
            sp = self.config.get("wallpaper.save_path", "./wallpapers/")
            if not os.path.exists(sp):
                return
            files = []
            with os.scandir(sp) as it:
                for entry in it:
                    if entry.name.startswith("wp_") and entry.name.endswith(".jpg"):
                        files.append((entry.path, entry.stat().st_mtime))
            if len(files) <= MAX_WALLPAPER_FILES:
                return
            files.sort(key=lambda x: x[1])
            to_delete = len(files) - MAX_WALLPAPER_FILES
            for path, _ in files[:to_delete]:
                try:
                    os.remove(path)
                except OSError:
                    pass
            logger.info(f"清理旧壁纸: 删除 {to_delete} 个")
        except Exception as e:
            logger.error(f"壁纸清理失败: {e}")
