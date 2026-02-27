"""音乐播放管理 - 队列播放 + 多播放模式"""

from PyQt6.QtCore import QObject, QUrl, pyqtSignal, QThread, QTimer, QMutex, QMutexLocker
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput

from core.config_manager import ConfigManager
from core.api_client import APIClient
from core.local_music_db import LocalMusicDB
from utils.logger import logger
from utils.constants import (
    MAX_SKIP_RETRY, MAX_NET_RETRY,
    RETRY_BASE_DELAY_MS, RETRY_MAX_DELAY_MS,
    NEXT_SONG_DELAY_MS, PLAYER_ERROR_DELAY_MS,
    WORKER_TIMEOUT_MS, MUSIC_SOURCE_LOCAL, LOCAL_DB_PATH,
    PRELOAD_MAX_ATTEMPTS_API, PRELOAD_MAX_ATTEMPTS_LOCAL,
    PRELOAD_TRIGGER_RATIO, SEAMLESS_SWITCH_DELAY_MS,
    POSITION_POLL_INTERVAL_MS, PlaybackState,
    PLAY_MODE_DATABASE, PLAY_MODE_PLAYLIST, PLAY_MODE_SEARCH,
)


class MusicFetchWorker(QThread):
    finished = pyqtSignal(int, dict)
    error = pyqtSignal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api = None
        self._url = ""
        self._cat = ""
        self._request_id = 0
        self._cancelled = False

    def setup(self, api, url, cat, request_id: int):
        self._api = api
        self._url = url
        self._cat = cat
        self._request_id = request_id
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        rid = self._request_id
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
                self.finished.emit(rid, data)
        except Exception as e:
            if not self._cancelled:
                self.error.emit(rid, str(e))


class LocalFetchWorker(QThread):
    finished = pyqtSignal(int, dict)
    error = pyqtSignal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = None
        self._api = None
        self._exclude_id = None
        self._request_id = 0
        self._cancelled = False

    def setup(self, db: LocalMusicDB, api: APIClient, exclude_id: int, request_id: int):
        self._db = db
        self._api = api
        self._exclude_id = exclude_id
        self._request_id = request_id
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        rid = self._request_id
        try:
            if self._cancelled:
                return

            data = self._db.get_random_song_exclude(self._exclude_id)
            if self._cancelled:
                return

            if not data:
                self.error.emit(rid, "本地曲库为空")
                return

            mp3url = data.get("mp3url", "")
            if not mp3url:
                data["_playable"] = False
                data["_skip_reason"] = "无播放地址"
                self.finished.emit(rid, data)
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
                self.finished.emit(rid, data)

        except Exception as e:
            if not self._cancelled:
                self.error.emit(rid, str(e))


class QueueFetchWorker(QThread):
    finished = pyqtSignal(int, dict)
    error = pyqtSignal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api = None
        self._song = None
        self._request_id = 0
        self._cancelled = False

    def setup(self, api, song_dict, request_id: int):
        self._api = api
        self._song = song_dict
        self._request_id = request_id
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        rid = self._request_id
        try:
            if self._cancelled or not self._song:
                return

            data = dict(self._song)
            mp3url = data.get("mp3url", "")
            if not mp3url:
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
                self.finished.emit(rid, data)
        except Exception as e:
            if not self._cancelled:
                self.error.emit(rid, str(e))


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

        for attempt in range(PRELOAD_MAX_ATTEMPTS_LOCAL):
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

                self.finished.emit(data)
                return

            except Exception as e:
                logger.debug(f"本地预加载异常({attempt + 1}): {e}")

    def _preload_api(self):
        for attempt in range(PRELOAD_MAX_ATTEMPTS_API):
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
                    self.finished.emit(data)
                    return

            except Exception as e:
                logger.debug(f"API预加载异常({attempt + 1}): {e}")
                if not self._cancelled:
                    self.msleep(500)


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
    play_mode_changed = pyqtSignal(str)
    queue_updated = pyqtSignal(int, int)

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
        self._request_id = 0
        self._cleaned_up = False

        self._play_mode = PLAY_MODE_DATABASE
        self._play_queue = []
        self._queue_index = -1

        self._fetch_w = None
        self._local_fetch_w = None
        self._queue_fetch_w = None
        self._cover_w = None
        self._preload_w = None
        self._preloaded_song = None
        self._preload_triggered = False
        self._pending_song = None

        self._retry_timer = QTimer(self)
        self._retry_timer.setSingleShot(True)
        self._retry_timer.timeout.connect(self._do_delayed_retry)

        self._mutex = QMutex()
        self._last_pos = -1
        self._last_reported_second = -1

        self._pos_timer = QTimer(self)
        self._pos_timer.setInterval(POSITION_POLL_INTERVAL_MS)
        self._pos_timer.timeout.connect(self._poll_position)

        vol = self.config.get("music.volume", 70)
        self._audio.setVolume(vol / 100.0)

        self._player.mediaStatusChanged.connect(self._on_media_status)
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

    @property
    def play_mode(self) -> str:
        return self._play_mode

    @property
    def local_db(self) -> LocalMusicDB:
        return self._local_db

    @property
    def is_auto_play(self) -> bool:
        return self.config.get("music.auto_play", False)

    def set_auto_play(self, v: bool):
        self.config.set("music.auto_play", v)
        self.auto_play_toggled.emit(v)

    def set_play_mode(self, mode: str):
        old = self._play_mode
        self._play_mode = mode
        logger.info(f"播放模式: {old} → {mode}")

        if mode == PLAY_MODE_DATABASE:
            self._play_queue = []
            self._queue_index = -1
        elif mode == PLAY_MODE_PLAYLIST:
            self._load_playlist_queue()

        self.play_mode_changed.emit(mode)
        self.queue_updated.emit(self._queue_index, len(self._play_queue))

    def set_search_results(self, songs: list):
        self._play_queue = list(songs)
        self._queue_index = -1
        self._play_mode = PLAY_MODE_SEARCH
        self.play_mode_changed.emit(PLAY_MODE_SEARCH)
        self.queue_updated.emit(0, len(songs))
        logger.info(f"搜索结果队列: {len(songs)} 首")

    def _load_playlist_queue(self):
        self._play_queue = self._local_db.playlist_get_all()
        self._queue_index = -1
        self.queue_updated.emit(0, len(self._play_queue))
        logger.info(f"播放列表队列: {len(self._play_queue)} 首")

    def load_playlist_from_category(self, category_id: int, start_index: int = 0):
        # 加载新的播放列表
        new_queue = self._local_db.playlist_get_by_category(category_id)
        if not new_queue:
            self.error_occurred.emit("播放列表为空")
            return
        
        # 平滑过渡：先加载队列，然后在当前歌曲播放结束后切换
        self._play_queue = new_queue
        self._queue_index = start_index - 1
        if self._queue_index < -1:
            self._queue_index = -1
        self._play_mode = PLAY_MODE_PLAYLIST
        self.play_mode_changed.emit(PLAY_MODE_PLAYLIST)
        self.queue_updated.emit(self._queue_index, len(self._play_queue))
        logger.info(f"加载播放列表(分类{category_id}): {len(self._play_queue)} 首, 从索引 {start_index} 开始")
        
        # 立即开始播放新目录
        self.load_and_play()

    def refresh_playlist(self):
        if self._play_mode == PLAY_MODE_PLAYLIST:
            current_id = self._song.get("id")
            self._play_queue = self._local_db.playlist_get_all()
            if current_id:
                for i, s in enumerate(self._play_queue):
                    if s.get("id") == current_id:
                        self._queue_index = i
                        break
            self.queue_updated.emit(self._queue_index, len(self._play_queue))

    def play_random(self):
        if self.music_source == MUSIC_SOURCE_LOCAL:
            self._play_random_local()
        else:
            self._play_random_api()

    def _play_random_local(self):
        if not self._local_db.is_available:
            self.error_occurred.emit("本地曲库为空")
            return
        current_id = self._song.get("id") if self._song.get("_source") == "local" else None
        song = self._local_db.get_random_song_exclude(current_id)
        if song:
            self.play_song_immediate(song)
        else:
            self.error_occurred.emit("无法获取随机歌曲")

    def _play_random_api(self):
        self._auto_play = True
        self._skip_count = 0
        self._net_retries = 0
        self._fetch_song()

    def set_volume_immediate(self, v: int):
        self._audio.setVolume(max(0, min(v, 100)) / 100.0)

    def set_volume(self, v: int):
        self.set_volume_immediate(v)
        self.config.set("music.volume", v)

    def get_volume(self) -> int:
        return int(self._audio.volume() * 100)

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

    def play_song_immediate(self, song_dict: dict):
        self._player.stop()
        self._player.setSource(QUrl())
        self._auto_play = True
        self._skip_count = 0
        self._net_retries = 0
        self._retry_timer.stop()

        self._fetch_song_from_dict(song_dict)

    def next_song(self):
        self._player.stop()
        self._player.setSource(QUrl())
        self._skip_count = 0
        self._net_retries = 0
        self._retry_timer.stop()
        self._auto_play = True

        if self._preloaded_song:
            song = self._preloaded_song
            self._preloaded_song = None
            self._play_song(song)
        else:
            self._fetch_song()

    def get_current_song(self) -> dict:
        return self._song.copy()

    def set_position(self, ms: int):
        dur = self._player.duration()
        ms = max(0, min(ms, dur)) if dur > 0 else max(0, ms)
        self._player.setPosition(ms)

    def _next_request_id(self) -> int:
        self._request_id += 1
        return self._request_id

    def _fetch_song(self):
        locker = QMutexLocker(self._mutex)
        if self._loading:
            return
        self._loading = True
        del locker

        self.loading_state.emit(True)

        if self._play_mode in (PLAY_MODE_PLAYLIST, PLAY_MODE_SEARCH):
            self._fetch_from_queue()
        elif self.music_source == MUSIC_SOURCE_LOCAL:
            self._fetch_local()
        else:
            self._fetch_api()

    def _fetch_from_queue(self):
        if not self._play_queue:
            locker = QMutexLocker(self._mutex)
            self._loading = False
            del locker
            self.loading_state.emit(False)
            mode_name = "播放列表" if self._play_mode == PLAY_MODE_PLAYLIST else "搜索结果"
            self.error_occurred.emit(f"{mode_name}为空")
            return

        self._queue_index += 1
        if self._queue_index >= len(self._play_queue):
            self._queue_index = 0

        song = self._play_queue[self._queue_index]
        self.queue_updated.emit(self._queue_index, len(self._play_queue))
        self._fetch_song_from_dict(song)

    def _fetch_song_from_dict(self, song_dict: dict):
        self._stop_worker(self._queue_fetch_w)

        if self._queue_fetch_w is None:
            self._queue_fetch_w = QueueFetchWorker(self)
            self._queue_fetch_w.finished.connect(self._on_fetched)
            self._queue_fetch_w.error.connect(self._on_fetch_err)

        rid = self._next_request_id()
        self._queue_fetch_w.setup(self.api, song_dict, rid)
        self._queue_fetch_w.start()

    def _fetch_api(self):
        self._stop_worker(self._fetch_w)

        if self._fetch_w is None:
            self._fetch_w = MusicFetchWorker(self)
            self._fetch_w.finished.connect(self._on_fetched)
            self._fetch_w.error.connect(self._on_fetch_err)

        rid = self._next_request_id()
        self._fetch_w.setup(
            self.api,
            self.config.get("music.api_url"),
            self.config.get("music.category", "榜单随机歌曲"),
            rid
        )
        self._fetch_w.start()

    def _fetch_local(self):
        if not self._local_db.is_available:
            locker = QMutexLocker(self._mutex)
            self._loading = False
            del locker
            self.loading_state.emit(False)
            self.error_occurred.emit("本地曲库为空，请先导入歌曲或切换到API模式")
            return

        self._stop_worker(self._local_fetch_w)

        if self._local_fetch_w is None:
            self._local_fetch_w = LocalFetchWorker(self)
            self._local_fetch_w.finished.connect(self._on_fetched)
            self._local_fetch_w.error.connect(self._on_fetch_err)

        current_id = self._song.get("id") if self._song.get("_source") == "local" else None
        rid = self._next_request_id()
        self._local_fetch_w.setup(self._local_db, self.api, current_id, rid)
        self._local_fetch_w.start()

    def _immediate_retry(self):
        locker = QMutexLocker(self._mutex)
        self._loading = False
        del locker
        self._fetch_song()

    def _delayed_retry(self, delay_ms: int):
        locker = QMutexLocker(self._mutex)
        self._loading = False
        del locker
        self._retry_timer.start(delay_ms)

    def _do_delayed_retry(self):
        self._fetch_song()

    def _net_retry_delay(self) -> int:
        delay = RETRY_BASE_DELAY_MS * (2 ** (self._net_retries - 1))
        return min(delay, RETRY_MAX_DELAY_MS)

    def _start_preload(self):
        if self._play_mode in (PLAY_MODE_PLAYLIST, PLAY_MODE_SEARCH):
            return
        if self._preloaded_song is not None:
            return
        if self._preload_w and self._preload_w.isRunning():
            return

        self._stop_worker(self._preload_w)

        current_id = self._song.get("id") if self._song.get("_source") == "local" else None

        if self._preload_w is None:
            self._preload_w = PreloadWorker(self)
            self._preload_w.finished.connect(self._on_preloaded)

        self._preload_w.setup(
            source=self.music_source,
            api=self.api,
            db=self._local_db if self.music_source == MUSIC_SOURCE_LOCAL else None,
            url=self.config.get("music.api_url", ""),
            cat=self.config.get("music.category", "榜单随机歌曲"),
            exclude_id=current_id
        )
        self._preload_w.start()

    def _on_preloaded(self, data: dict):
        self._preloaded_song = data

    def _play_song(self, data: dict):
        self._skip_count = 0
        self._net_retries = 0
        self._song = data
        self._preload_triggered = False
        self._last_pos = -1
        self._last_reported_second = -1
        self.loading_state.emit(False)

        name = data.get("name", "?")
        artist = data.get("nickname", "?")
        real_url = data.get("_real_mp3url", "") or data.get("mp3url", "")
        source = data.get("_source", "api")

        logger.info(f"播放[{source}]: {name} - {artist}")

        self._player.stop()
        self._player.setSource(QUrl(real_url))
        self.song_changed.emit(data)

        if source == "local" and data.get("id"):
            self._local_db.mark_played(data["id"])

        pic = data.get("picurl", "")
        if pic:
            self._start_cover_download(pic)

        if self._auto_play:
            self._player.play()

    def _play_pending_song(self):
        song = self._pending_song
        self._pending_song = None
        if song and not self._cleaned_up:
            self._play_song(song)

    def _start_cover_download(self, pic_url: str):
        self._stop_worker(self._cover_w)

        if self._cover_w is None:
            self._cover_w = CoverWorker(self)
            self._cover_w.finished.connect(self.cover_downloaded.emit)

        self._cover_w.setup(self.api, pic_url)
        self._cover_w.start()

    def _on_fetched(self, request_id: int, data: dict):
        if request_id != self._request_id:
            return

        locker = QMutexLocker(self._mutex)
        self._loading = False
        del locker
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

    def _on_fetch_err(self, request_id: int, msg: str):
        if request_id != self._request_id:
            return

        locker = QMutexLocker(self._mutex)
        self._loading = False
        del locker
        self.loading_state.emit(False)

        self._net_retries += 1
        if self._net_retries <= MAX_NET_RETRY:
            delay = self._net_retry_delay()
            logger.warning(f"获取错误 ({self._net_retries}/{MAX_NET_RETRY}), {delay}ms 后重试")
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

            if self._preloaded_song and self._play_mode == PLAY_MODE_DATABASE:
                self._pending_song = self._preloaded_song
                self._preloaded_song = None
                self._preload_triggered = False
                QTimer.singleShot(SEAMLESS_SWITCH_DELAY_MS, self._play_pending_song)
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
        if not self._cleaned_up:
            self._auto_play = True
            self._fetch_song()

    def _on_state(self, state):
        m = {
            QMediaPlayer.PlaybackState.PlayingState: PlaybackState.PLAYING,
            QMediaPlayer.PlaybackState.PausedState: PlaybackState.PAUSED,
            QMediaPlayer.PlaybackState.StoppedState: PlaybackState.STOPPED,
        }
        ps = m.get(state, PlaybackState.STOPPED)
        self.state_changed.emit(ps)

        if state == QMediaPlayer.PlaybackState.PlayingState:
            self._pos_timer.start()
        else:
            self._pos_timer.stop()
            if state == QMediaPlayer.PlaybackState.PausedState:
                self._emit_position()

    def _poll_position(self):
        self._emit_position()

    def _emit_position(self):
        pos = self._player.position()
        dur = self._player.duration()
        sec = pos // 1000
        if sec != self._last_reported_second or pos < self._last_pos:
            self._last_reported_second = sec
            self._last_pos = pos
            self.progress_changed.emit(pos, dur)
        if dur > 0 and not self._preload_triggered and pos > dur * PRELOAD_TRIGGER_RATIO:
            self._preload_triggered = True
            self._start_preload()

    def _on_player_err(self, error, msg):
        logger.error(f"播放器错误: {error} - {msg}")
        self._net_retries += 1
        if self._net_retries <= MAX_NET_RETRY:
            self._delayed_retry(PLAYER_ERROR_DELAY_MS)
        else:
            self._net_retries = 0
            self.error_occurred.emit(f"播放错误: {msg}")

    @staticmethod
    def _stop_worker(worker):
        if worker is None or not worker.isRunning():
            return
        worker.cancel()
        worker.quit()
        worker.wait(WORKER_TIMEOUT_MS)

    def cleanup(self):
        self._cleaned_up = True
        logger.info("音乐管理器清理...")
        self._retry_timer.stop()
        self._pos_timer.stop()
        self._player.stop()

        for w in (self._fetch_w, self._local_fetch_w, self._queue_fetch_w,
                  self._cover_w, self._preload_w):
            self._stop_worker(w)

        self._preloaded_song = None
        self._pending_song = None
        self._local_db.close()
        logger.info("音乐管理器已清理")
