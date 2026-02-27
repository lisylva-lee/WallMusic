"""WallMusic 入口 - GC调优 + 高DPI + 日志清理"""

import sys, os, gc, time, traceback
from pathlib import Path

project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


class FFmpegFilter:
    _FILTER = (
        'timescale not set','Failed to send close','Input #','Stream #',
        'Duration:','Metadata:','major_brand','minor_version','compatible_brands',
        'creation_time','sort_name','sort_album','sort_artist','sort_composer',
        'sort_album_artist','album_artist','copyright','lyrics','genre',
        'track','disc','date','ISRC','UPC','LABEL','PERFORMER','RELEASETIME',
        'handler_name','vendor_id','encoder','attached pic','bitrate:',
        'tbr,','tbn','HTTP error','Could not open','OpenType support',
        'qt.text.font','mp3float','Could not update timestamps','mov,mp4,m4a',
        'tls @','https @','alac','Audio:','Video:','mjpeg','start:',
        'title','artist','album','composer','FFREPORT','http @','tcp @',
    )
    def __init__(self, orig): self._orig = orig
    def write(self, text):
        if text and text.strip():
            for kw in self._FILTER:
                if kw in text: return len(text)
        return self._orig.write(text)
    def flush(self): return self._orig.flush()
    def fileno(self): return self._orig.fileno()
    def isatty(self): return self._orig.isatty()
    def __getattr__(self, n): return getattr(self._orig, n)


def suppress_ffmpeg_logs():
    os.environ["AV_LOG_LEVEL"] = "error"
    os.environ["FFREPORT"] = ""
    os.environ["QT_LOGGING_RULES"] = "qt.multimedia.ffmpeg=false;qt.multimedia.ffmpeg.mediadataholder=false;qt.text.font.db=false"
    if getattr(sys,'frozen',False):
        try: sys.stderr = open(os.devnull,'w')
        except: pass
    else:
        try: sys.stderr = FFmpegFilter(sys.__stderr__)
        except: pass


def create_directories():
    for d in ["wallpapers","logs",os.path.join("resources","styles"),os.path.join("resources","icons")]:
        os.makedirs(d, exist_ok=True)


def cleanup_old_logs():
    from utils.constants import LOG_RETENTION_DAYS
    log_dir = Path("logs")
    if not log_dir.exists(): return
    cutoff = time.time() - LOG_RETENTION_DAYS * 86400
    for f in log_dir.iterdir():
        if f.is_file() and f.suffix == ".log" and f.stat().st_mtime < cutoff:
            try: f.unlink()
            except: pass


def set_app_icon(app):
    from PyQt6.QtGui import QIcon
    for p in [os.path.join("resources","icons","app.ico"), os.path.join("resources","icons","app.png")]:
        if os.path.exists(p):
            icon = QIcon(p)
            if not icon.isNull(): app.setWindowIcon(icon); return


def global_exception_handler(et, ev, tb):
    if issubclass(et, KeyboardInterrupt): sys.__excepthook__(et,ev,tb); return
    from utils.logger import logger
    from PyQt6.QtWidgets import QApplication, QMessageBox
    logger.critical(f"未捕获异常\n{''.join(traceback.format_exception(et,ev,tb))}")
    try:
        app = QApplication.instance()
        if app: QMessageBox.critical(None, "WallMusic 错误", f"{et.__name__}: {ev}")
    except: pass


def main():
    t0 = time.perf_counter()
    from utils.constants import APP_NAME, APP_VERSION, GC_THRESHOLD

    gc.set_threshold(*GC_THRESHOLD)
    suppress_ffmpeg_logs()
    sys.excepthook = global_exception_handler
    create_directories()
    cleanup_old_logs()

    from utils.logger import logger
    logger.info(f"{'='*40}")
    logger.info(f"{APP_NAME} v{APP_VERSION} 启动")
    logger.info(f"{'='*40}")

    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    os.environ.setdefault("QT_SCALE_FACTOR_ROUNDING_POLICY", "PassThrough")

    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QFont

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    set_app_icon(app)

    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"wallmusic.player.{APP_NAME}.1")
    except: pass

    app.setFont(QFont("Microsoft YaHei", 9))

    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    screen = app.primaryScreen()
    if screen:
        geo = screen.availableGeometry()
        window.move((geo.width()-window.width())//2, (geo.height()-window.height())//2)

    logger.info(f"应用就绪 (启动耗时: {(time.perf_counter()-t0)*1000:.0f}ms)")

    app.aboutToQuit.connect(lambda: window.cleanup())

    exit_code = app.exec()
    logger.info(f"{APP_NAME} 退出({exit_code})")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
