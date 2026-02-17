"""音乐播放管理 - API + 本地DB 双音乐源"""

from PyQt6.QtCore import QObject, QUrl, pyqtSignal, QThread, QTimer, QMutex
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput

from core.config_manager import ConfigManager
from core.api_client import APIClient
from core.local_music_db import LocalMusicDB
from utils.logger import logger
from utils.constants import (
    MAX_SKIP_RETRY, MAX_NET_RETRY,
    RETRY_BASE_DELAY_MS, RETRY_MAX_DELAY_MS,
    NEXT_SONG_DELAY_MS, PLAYER_ERROR_DELAY_MS,
    WORKER_TIMEOUT_MS, MUSIC_SOURCE_LOCAL, LOCAL_DB_PATH
)


class MusicFetchWorker(QThread):
    """API模式：获取歌曲 + 解析MP3真实地址"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api = None
        self._url = ""
        self._cat = ""
        self._cancelled = False

    def setup(self, api, url, cat):
        self._api = api
        self._url = url
        self._cat = cat
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            if self._cancelled:
                return
            data = self._api.fetch_music_info(self._url, self._cat)
            if self._cancelled:
                return

            mp3url = data.get("mp3url", "")
            if not mp3url:
                data["_real_mp3url"] = ""
                data["_playable"] = False
                data["_skip_reason"] = "无播放地址"
            else:
                real_url = self._api.resolve_mp3_url(mp3url)
                if self._cancelled:
                    return
                if real_url:
                    data["_real_mp3url"] = real_url
                    data["_playable"] = True
                else:
                    data["_real_mp3url"] = ""
                    data["_playable"] = False
                    data["_skip_reason"] = "404/不可播放"

            if not self._cancelled:
                self.finished.emit(data)
        except Exception as e:
            if not self._cancelled:
                self.error.emit(str(e))


class LocalFetchWorker(QThread):
    """本地DB模式：从数据库取歌曲 + 解析Alist链接"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = None
        self._api = None
        self._exclude_id = None
        self._cancelled = False

    def setup(self, db: LocalMusicDB, api: APIClient, exclude_id: int = None):
        self._db = db
        self._api = api
        self._exclude_id = exclude_id
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            if self._cancelled:
                return

            data = self._db.get_random_song_exclude(self._exclude_id)
            if self._cancelled:
                return

            if not data:
                self.error.emit("本地曲库为空")
                return

            mp3url = data.get("mp3url", "")
            if not mp3url:
                data["_playable"] = False
                data["_skip_reason"] = "无播放地址"
                self.finished.emit(data)
                return

            real_url = self._api.resolve_mp3_url(mp3url)
            if self._cancelled:
                return

            if real_url:
                data["_real_mp3url"] = real_url
                data["_playable"] = True
            else:
                data["_real_mp3url"] = ""
                data["_playable"] = False
                data["_skip_reason"] = "404/不可播放"

            if not self._cancelled:
                self.finished.emit(data)

        except Exception as e:
            if not self._cancelled:
                self.error.emit(str(e))


class CoverWorker(QThread):
    finished = pyqtSignal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api = None
        self._url = ""
        self._cancelled = False

    def setup(self, api, url):
        self._api = api
        self._url = url
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            if self._cancelled:
                return
            data = self._api.download_image(self._url)
            if not self._cancelled and data:
                self.finished.emit(data)
        except Exception:
            pass


class PreloadWorker(QThread):
    """预加载：根据当前音乐源选择获取方式"""
    finished = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api = None
        self._db = None
        self._source = "api"
        self._url = ""
        self._cat = ""
        self._exclude_id = None
        self._cancelled = False
        self._max_attempts = 10

    def setup(self, source: str, api: APIClient, db: LocalMusicDB = None,
              url: str = "", cat: str = "", exclude_id: int = None):
        self._source = source
        self._api = api
        self._db = db
        self._url = url
        self._cat = cat
        self._exclude_id = exclude_id
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        if self._source == MUSIC_SOURCE_LOCAL:
            self._preload_local()
        else:
            self._preload_api()

    def _preload_local(self):
        if not self._db or self._cancelled:
            return

        for attempt in range(3):
            if self._cancelled:
                return
            try:
                data = self._db.get_random_song_exclude(self._exclude_id)
                if not data:
                    return

                mp3url = data.get("mp3url", "")
                if not mp3url:
                    continue

                real_url = self._api.resolve_mp3_url(mp3url)
                if self._cancelled:
                    return

                data["_real_mp3url"] = real_url or mp3url
                data["_playable"] = True

                logger.info(f"预加载就绪(本地): {data.get('name', '?')}")
                self.finished.emit(data)
                return

            except Exception as e:
                logger.debug(f"本地预加载异常 ({attempt + 1}): {e}")

    def _preload_api(self):
        for attempt in range(self._max_attempts):
            if self._cancelled:
                return
            try:
                data = self._api.fetch_music_info(self._url, self._cat)
                if self._cancelled:
                    return

                mp3url = data.get("mp3url", "")
                if not mp3url:
                    continue

                real_url = self._api.resolve_mp3_url(mp3url)
                if self._cancelled:
                    return

                if real_url:
                    data["_real_mp3url"] = real_url
                    data["_playable"] = True
                    logger.info(f"预加载就绪(API): {data.get('name', '?')}")
                    self.finished.emit(data)
                    return
                else:
                    logger.debug(f"预加载跳过 ({attempt + 1}): {data.get('name', '?')} (404)")

            except Exception as e:
                logger.debug(f"API预加载异常 ({attempt + 1}): {e}")

        logger.debug("预加载未找到可用歌曲")


class MusicManager(QObject):

    song_changed = pyqtSignal(dict)
    state_changed = pyqtSignal(str)
    progress_changed = pyqtSignal(int, int)
    error_occurred = pyqtSignal(str)
    loading_state = pyqtSignal(bool)
    cover_downloaded = pyqtSignal(bytes)
    auto_play_toggled = pyqtSignal(bool)
    song_skipped = pyqtSignal(str, str)
    source_changed = pyqtSignal(str)

    def __init__(self, config_manager: ConfigManager, api_client: APIClient):
        super().__init__()
        self.config = config_manager
        self.api = api_client

        db_path = self.config.get("music.local_db_path", LOCAL_DB_PATH)
        self._local_db = LocalMusicDB(db_path)

        self._player = QMediaPlayer()
        self._audio = QAudioOutput()
        self._player.setAudioOutput(self._audio)

        self._song = {}
        self._loading = False
        self._auto_play = False
        self._skip_count = 0
        self._net_retries = 0

        self._fetch_w = None
        self._local_fetch_w = None
        self._cover_w = None
        self._preload_w = None

        self._preloaded_song = None
        self._preload_triggered = False

        self._retry_timer = QTimer(self)
        self._retry_timer.setSingleShot(True)
        self._retry_timer.timeout.connect(self._do_delayed_retry)

        self._mutex = QMutex()
        self._last_pos = -1

        vol = self.config.get("music.volume", 70)
        self._audio.setVolume(vol / 100.0)

        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.positionChanged.connect(self._on_pos)
        self._player.errorOccurred.connect(self._on_player_err)
        self._player.playbackStateChanged.connect(self._on_state)

    @property
    def music_source(self) -> str:
        return self.config.get("music.source", "api")

    def set_music_source(self, source: str):
        self.config.set("music.source", source)
        self._preloaded_song = None
        self._preload_triggered = False
        self.source_changed.emit(source)
        logger.info(f"音乐源切换: {source}")

        if self.is_auto_play:
            self.load_and_play()

    @property
    def local_db(self) -> LocalMusicDB:
        return self._local_db

    @property
    def is_auto_play(self) -> bool:
        return self.config.get("music.auto_play", False)

    def set_auto_play(self, v: bool):
        self.config.set("music.auto_play", v)
        self.auto_play_toggled.emit(v)

    def start_auto_play_if_enabled(self):
        if self.is_auto_play:
            self.load_and_play()

    def load_and_play(self):
        self._auto_play = True
        self._skip_count = 0
        self._net_retries = 0
        self._fetch_song()

    def play(self):
        if self._player.source().isEmpty():
            self.load_and_play()
        else:
            self._player.play()

    def pause(self):
        self._player.pause()

    def toggle_play_pause(self):
        s = self._player.playbackState()
        if s == QMediaPlayer.PlaybackState.PlayingState:
            self.pause()
        elif s == QMediaPlayer.PlaybackState.PausedState:
            self.play()
        else:
            self.play()

    def next_song(self):
        self._player.stop()
        self._player.setSource(QUrl())
        self._skip_count = 0
        self._net_retries = 0
        self._retry_timer.stop()
        self._auto_play = True

        if self._preloaded_song:
            logger.info("使用预加载歌曲")
            song = self._preloaded_song
            self._preloaded_song = None
            self._play_song(song)
        else:
            self._fetch_song()

    def set_volume(self, v: int):
        self._audio.setVolume(v / 100.0)
        self.config.set("music.volume", v)

    def get_volume(self) -> int:
        return int(self._audio.volume() * 100)

    def get_current_song(self) -> dict:
        return self._song.copy()

    def set_position(self, ms: int):
        self._player.setPosition(ms)

    def _fetch_song(self):
        self._mutex.lock()
        if self._loading:
            self._mutex.unlock()
            return
        self._loading = True
        self._mutex.unlock()

        self.loading_state.emit(True)

        if self.music_source == MUSIC_SOURCE_LOCAL:
            self._fetch_local()
        else:
            self._fetch_api()

    def _fetch_api(self):
        self._kill_fetch()

        self._fetch_w = MusicFetchWorker(self)
        self._fetch_w.setup(
            self.api,
            self.config.get("music.api_url"),
            self.config.get("music.category", "榜单随机歌曲")
        )
        self._fetch_w.finished.connect(self._on_fetched)
        self._fetch_w.error.connect(self._on_fetch_err)
        self._fetch_w.start()

    def _fetch_local(self):
        if not self._local_db.is_available:
            self._mutex.lock()
            self._loading = False
            self._mutex.unlock()
            self.loading_state.emit(False)
            self.error_occurred.emit("本地曲库为空，请先导入歌曲或切换到API模式")
            return

        self._kill_local_fetch()

        current_id = self._song.get("id") if self._song.get("_source") == "local" else None

        self._local_fetch_w = LocalFetchWorker(self)
        self._local_fetch_w.setup(self._local_db, self.api, current_id)
        self._local_fetch_w.finished.connect(self._on_fetched)
        self._local_fetch_w.error.connect(self._on_fetch_err)
        self._local_fetch_w.start()

    def _immediate_retry(self):
        self._mutex.lock()
        self._loading = False
        self._mutex.unlock()
        self._fetch_song()

    def _delayed_retry(self, delay_ms: int):
        self._mutex.lock()
        self._loading = False
        self._mutex.unlock()
        self._retry_timer.start(delay_ms)

    def _do_delayed_retry(self):
        self._fetch_song()

    def _net_retry_delay(self) -> int:
        delay = RETRY_BASE_DELAY_MS * (2 ** (self._net_retries - 1))
        return min(delay, RETRY_MAX_DELAY_MS)

    def _start_preload(self):
        if self._preloaded_song is not None:
            return
        if self._preload_w and self._preload_w.isRunning():
            return

        logger.debug("开始预加载...")
        self._kill_preload()

        current_id = self._song.get("id") if self._song.get("_source") == "local" else None

        self._preload_w = PreloadWorker(self)
        self._preload_w.setup(
            source=self.music_source,
            api=self.api,
            db=self._local_db if self.music_source == MUSIC_SOURCE_LOCAL else None,
            url=self.config.get("music.api_url", ""),
            cat=self.config.get("music.category", "榜单随机歌曲"),
            exclude_id=current_id
        )
        self._preload_w.finished.connect(self._on_preloaded)
        self._preload_w.start()

    def _on_preloaded(self, data: dict):
        self._preloaded_song = data
        logger.info(f"预加载就绪: {data.get('name', '?')}")

    def _play_song(self, data: dict):
        self._skip_count = 0
        self._net_retries = 0
        self._song = data
        self._preload_triggered = False

        self.loading_state.emit(False)

        name = data.get("name", "?")
        artist = data.get("nickname", "?")
        real_url = data.get("_real_mp3url", "") or data.get("mp3url", "")
        source = data.get("_source", "api")

        logger.info(f"播放[{source}]: {name} - {artist}")

        self._player.stop()
        self._player.setSource(QUrl())
        self._player.setSource(QUrl(real_url))
        self.song_changed.emit(data)

        if source == "local" and data.get("id"):
            self._local_db.mark_played(data["id"])

        pic = data.get("picurl", "")
        if pic:
            self._kill_cover()
            self._cover_w = CoverWorker(self)
            self._cover_w.setup(self.api, pic)
            self._cover_w.finished.connect(self.cover_downloaded.emit)
            self._cover_w.start()

        if self._auto_play:
            self._player.play()

    def _on_fetched(self, data: dict):
        self._mutex.lock()
        self._loading = False
        self._mutex.unlock()
        self.loading_state.emit(False)

        playable = data.get("_playable", False)
        name = data.get("name", "未知")
        skip_reason = data.get("_skip_reason", "")

        if not playable:
            self._skip_count += 1
            logger.info(f"跳过 ({self._skip_count}/{MAX_SKIP_RETRY}): {name} ({skip_reason})")
            self.song_skipped.emit(name, skip_reason)

            if self._skip_count < MAX_SKIP_RETRY:
                self._immediate_retry()
            else:
                self._skip_count = 0
                self.error_occurred.emit(f"连续 {MAX_SKIP_RETRY} 首无法播放")
            return

        self._play_song(data)

    def _on_fetch_err(self, msg: str):
        self._mutex.lock()
        self._loading = False
        self._mutex.unlock()
        self.loading_state.emit(False)

        self._net_retries += 1
        if self._net_retries <= MAX_NET_RETRY:
            delay = self._net_retry_delay()
            logger.warning(f"获取错误 ({self._net_retries}/{MAX_NET_RETRY})，{delay}ms 后重试")
            self._delayed_retry(delay)
        else:
            self._net_retries = 0
            self.error_occurred.emit(f"获取失败: {msg}")

    def _on_media_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            logger.info("播放结束")
            self._player.stop()
            self._player.setSource(QUrl())
            self._skip_count = 0
            self._net_retries = 0
            self._auto_play = True

            if self._preloaded_song:
                logger.info("无缝切换")
                song = self._preloaded_song
                self._preloaded_song = None
                self._preload_triggered = False
                QTimer.singleShot(200, lambda: self._play_song(song))
            else:
                QTimer.singleShot(NEXT_SONG_DELAY_MS, self._auto_next)

        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._net_retries += 1
            if self._net_retries <= MAX_NET_RETRY:
                self._delayed_retry(PLAYER_ERROR_DELAY_MS)
            else:
                self._net_retries = 0
                self.error_occurred.emit("播放失败")

    def _auto_next(self):
        self._auto_play = True
        self._fetch_song()

    def _on_pos(self, pos):
        dur = self._player.duration()
        if abs(pos - self._last_pos) >= 200 or pos < self._last_pos:
            self._last_pos = pos
            self.progress_changed.emit(pos, dur)

        if dur > 0 and not self._preload_triggered and pos > dur * 0.5:
            self._preload_triggered = True
            self._start_preload()

    def _on_state(self, state):
        m = {
            QMediaPlayer.PlaybackState.PlayingState: "playing",
            QMediaPlayer.PlaybackState.PausedState: "paused",
            QMediaPlayer.PlaybackState.StoppedState: "stopped",
        }
        self.state_changed.emit(m.get(state, "stopped"))

    def _on_player_err(self, error, msg):
        logger.error(f"播放器错误: {error} - {msg}")
        self._net_retries += 1
        if self._net_retries <= MAX_NET_RETRY:
            self._delayed_retry(PLAYER_ERROR_DELAY_MS)
        else:
            self._net_retries = 0
            self.error_occurred.emit(f"播放错误: {msg}")

    def _kill_fetch(self):
        if self._fetch_w and self._fetch_w.isRunning():
            self._fetch_w.cancel()
            self._fetch_w.quit()
            self._fetch_w.wait(WORKER_TIMEOUT_MS)
            try:
                self._fetch_w.finished.disconnect()
                self._fetch_w.error.disconnect()
            except (TypeError, RuntimeError):
                pass

    def _kill_local_fetch(self):
        if self._local_fetch_w and self._local_fetch_w.isRunning():
            self._local_fetch_w.cancel()
            self._local_fetch_w.quit()
            self._local_fetch_w.wait(WORKER_TIMEOUT_MS)
            try:
                self._local_fetch_w.finished.disconnect()
                self._local_fetch_w.error.disconnect()
            except (TypeError, RuntimeError):
                pass

    def _kill_cover(self):
        if self._cover_w and self._cover_w.isRunning():
            self._cover_w.cancel()
            self._cover_w.quit()
            self._cover_w.wait(WORKER_TIMEOUT_MS)
            try:
                self._cover_w.finished.disconnect()
            except (TypeError, RuntimeError):
                pass

    def _kill_preload(self):
        if self._preload_w and self._preload_w.isRunning():
            self._preload_w.cancel()
            self._preload_w.quit()
            self._preload_w.wait(WORKER_TIMEOUT_MS)
            try:
                self._preload_w.finished.disconnect()
            except (TypeError, RuntimeError):
                pass

    def cleanup(self):
        logger.info("音乐管理器清理...")
        self._retry_timer.stop()
        self._player.stop()
        self._kill_fetch()
        self._kill_local_fetch()
        self._kill_cover()
        self._kill_preload()
        self._preloaded_song = None
        self._local_db.close()
        logger.info("音乐管理器已清理")
