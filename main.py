"""WallMusic 入口 - 全局异常保护 + FFmpeg stderr 彻底抑制"""

import sys
import os
import traceback

project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


class FFmpegFilter:
    """过滤 FFmpeg 的 stderr 输出"""

    _FILTER = (
        'timescale not set', 'Failed to send close',
        'Input #', 'Stream #', 'Duration:', 'Metadata:',
        'major_brand', 'minor_version', 'compatible_brands',
        'creation_time', 'sort_name', 'sort_album',
        'sort_artist', 'sort_composer', 'sort_album_artist',
        'album_artist', 'copyright', 'lyrics', 'genre',
        'track', 'disc', 'date', 'ISRC', 'UPC', 'LABEL',
        'PERFORMER', 'RELEASETIME', 'handler_name',
        'vendor_id', 'encoder', 'attached pic', 'bitrate:',
        'tbr,', 'tbn', 'HTTP error', 'Could not open',
        'OpenType support', 'qt.text.font', 'mp3float',
        'Could not update timestamps', 'mov,mp4,m4a',
        'tls @', 'https @', 'alac', 'Audio:', 'Video:',
        'mjpeg', 'start:', 'title', 'artist', 'album',
        'composer', 'FFREPORT', 'http @', 'tcp @',
    )

    def __init__(self, original):
        self._original = original

    def write(self, text):
        if text and text.strip():
            for kw in self._FILTER:
                if kw in text:
                    return len(text)
        return self._original.write(text)

    def flush(self):
        return self._original.flush()

    def fileno(self):
        return self._original.fileno()

    def isatty(self):
        return self._original.isatty()

    def __getattr__(self, name):
        return getattr(self._original, name)


def suppress_ffmpeg_logs():
    """抑制 FFmpeg / Qt Multimedia 的 verbose 日志"""
    os.environ["AV_LOG_LEVEL"] = "error"
    os.environ["FFREPORT"] = ""
    os.environ["QT_LOGGING_RULES"] = (
        "qt.multimedia.ffmpeg=false;"
        "qt.multimedia.ffmpeg.mediadataholder=false;"
        "qt.text.font.db=false"
    )

    if getattr(sys, 'frozen', False):
        try:
            sys.stderr = open(os.devnull, 'w')
        except Exception:
            pass
    else:
        try:
            sys.stderr = FFmpegFilter(sys.__stderr__)
        except Exception:
            pass


def create_directories():
    for d in ["wallpapers", "logs",
              os.path.join("resources", "styles"),
              os.path.join("resources", "icons")]:
        os.makedirs(d, exist_ok=True)


def set_app_icon(app):
    from PyQt6.QtGui import QIcon
    for path in [os.path.join("resources", "icons", "app.ico"),
                 os.path.join("resources", "icons", "app.png")]:
        if os.path.exists(path):
            icon = QIcon(path)
            if not icon.isNull():
                app.setWindowIcon(icon)
                return


def global_exception_handler(exc_type, exc_value, exc_tb):
    from utils.logger import logger
    from PyQt6.QtWidgets import QApplication, QMessageBox
    tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    logger.critical(f"未捕获异常:\n{tb_str}")
    try:
        app = QApplication.instance()
        if app:
            QMessageBox.critical(
                None, "WallMusic 错误",
                f"发生错误。\n{exc_type.__name__}: {exc_value}\n详情已记录到日志。"
            )
    except Exception:
        pass


def main():
    from utils.constants import APP_NAME

    suppress_ffmpeg_logs()
    sys.excepthook = global_exception_handler
    create_directories()

    from utils.logger import logger
    logger.info(f"{'=' * 40}")
    logger.info(f"{APP_NAME} v1.6.4 启动")
    logger.info(f"{'=' * 40}")

    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QFont

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    set_app_icon(app)

    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            f"wallmusic.player.{APP_NAME}.1"
        )
    except Exception:
        pass

    app.setFont(QFont("Microsoft YaHei", 9))

    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    screen = app.primaryScreen()
    if screen:
        geo = screen.availableGeometry()
        window.move(
            (geo.width() - window.width()) // 2,
            (geo.height() - window.height()) // 2
        )

    def on_about_to_quit():
        logger.info("退出清理...")
        try:
            window.cleanup()
            window.config_mgr.flush()
            if hasattr(window, 'api_client') and window.api_client:
                window.api_client.close()
            if hasattr(window, 'music_mgr') and window.music_mgr:
                if hasattr(window.music_mgr, 'local_db') and window.music_mgr.local_db:
                    window.music_mgr.local_db.close()
        except Exception as e:
            logger.error(f"退出清理异常: {e}")

    app.aboutToQuit.connect(on_about_to_quit)

    logger.info("应用就绪")
    exit_code = app.exec()
    logger.info(f"{APP_NAME} 退出 ({exit_code})")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
