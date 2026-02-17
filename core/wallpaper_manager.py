"""壁纸管理 - 线程安全 + 资源回收"""

import ctypes
import os
import time
import glob
import shutil
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, QThread, QMutex

from core.config_manager import ConfigManager
from core.api_client import APIClient
from utils.logger import logger
from utils.constants import MAX_WALLPAPER_FILES, WORKER_TIMEOUT_MS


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

    def run(self):
        try:
            if self._cancelled:
                return

            data = self._api_client.fetch_wallpaper(self._api_url)
            if not data or self._cancelled:
                if not self._cancelled:
                    self.error.emit("壁纸数据为空")
                return

            os.makedirs(self._save_path, exist_ok=True)

            filepath = os.path.abspath(
                os.path.join(self._save_path, f"wp_{int(time.time())}.jpg")
            )
            current_path = os.path.abspath(
                os.path.join(self._save_path, "current.jpg")
            )

            with open(current_path, 'wb') as f:
                f.write(data)

            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                os.link(current_path, filepath)
            except OSError:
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

        self._worker = None
        self._changing = False
        self._mutex = QMutex()

        self._cleanup_timer = QTimer(self)
        self._cleanup_timer.timeout.connect(self._cleanup)
        self._cleanup_timer.start(3600_000)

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
        self._kill_worker()

    def _kill_worker(self):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.quit()
            if not self._worker.wait(WORKER_TIMEOUT_MS):
                self._worker.terminate()
                self._worker.wait(3000)
            try:
                self._worker.finished.disconnect()
                self._worker.error.disconnect()
            except (TypeError, RuntimeError):
                pass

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
        self._mutex.lock()
        if self._changing:
            self._mutex.unlock()
            return
        self._changing = True
        self._mutex.unlock()

        self._kill_worker()

        self._worker = WallpaperWorker(self)
        self._worker.setup(
            self.api,
            self.config.get("wallpaper.api_url"),
            self.config.get("wallpaper.save_path", "./wallpapers/")
        )
        self._worker.finished.connect(self._on_ok)
        self._worker.error.connect(self._on_err)
        self._worker.start()

    def _on_ok(self, path: str):
        self._mutex.lock()
        self._changing = False
        self._mutex.unlock()

        if self._timer.isActive():
            self._remaining = self.config.get("wallpaper.interval_minutes", 30) * 60

        self.wallpaper_changed.emit(path)

    def _on_err(self, msg: str):
        self._mutex.lock()
        self._changing = False
        self._mutex.unlock()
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
            files = glob.glob(os.path.join(sp, "wp_*.jpg"))
            if len(files) <= MAX_WALLPAPER_FILES:
                return
            files.sort(key=os.path.getmtime)
            for f in files[:len(files) - MAX_WALLPAPER_FILES]:
                try:
                    os.remove(f)
                except OSError:
                    pass
            logger.info(f"清理旧壁纸: 删除 {len(files) - MAX_WALLPAPER_FILES} 个")
        except Exception as e:
            logger.error(f"壁纸清理失败: {e}")
