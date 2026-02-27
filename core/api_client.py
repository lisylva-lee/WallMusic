"""API客户端 - 2客户端 + 线程安全LRU + 流式下载 + 安全校验"""

import time
import threading
import httpx
from collections import OrderedDict
from urllib.parse import urlparse
from utils.logger import logger
from utils.constants import (
    REQUEST_TIMEOUT, COVER_CACHE_SIZE, COVER_CACHE_TTL,
    HTTP_MAX_CONNECTIONS, HTTP_MAX_KEEPALIVE, HTTP_KEEPALIVE_EXPIRY,
    HTTP_PROBE_MAX_CONNECTIONS, HTTP_PROBE_MAX_KEEPALIVE,
    HTTP_MAX_REDIRECTS, WALLPAPER_CHUNK_SIZE, MAX_IMAGE_DOWNLOAD_MB,
    ALLOWED_URL_SCHEMES,
)


class LRUCache:
    """线程安全 LRU 缓存，支持 TTL"""

    __slots__ = ('_cache', '_capacity', '_ttl', '_lock', '_hits', '_misses')

    def __init__(self, capacity: int, ttl: int = 0):
        self._cache: OrderedDict = OrderedDict()
        self._capacity = capacity
        self._ttl = ttl
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def get(self, key: str):
        with self._lock:
            if key in self._cache:
                value, ts = self._cache[key]
                if self._ttl > 0 and time.monotonic() - ts > self._ttl:
                    del self._cache[key]
                    self._misses += 1
                    return None
                self._cache.move_to_end(key)
                self._hits += 1
                return value
            self._misses += 1
            return None

    def put(self, key: str, value):
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            elif len(self._cache) >= self._capacity:
                self._cache.popitem(last=False)
            self._cache[key] = (value, time.monotonic())

    def clear(self):
        with self._lock:
            self._cache.clear()

    @property
    def stats(self) -> str:
        total = self._hits + self._misses
        rate = (self._hits / total * 100) if total > 0 else 0
        return f"size={len(self._cache)} hit={rate:.0f}%"


_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

_AUDIO_CONTENT_TYPES = frozenset(("audio", "mpeg", "octet-stream", "mp4"))


def _validate_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ALLOWED_URL_SCHEMES and bool(parsed.netloc)
    except Exception:
        return False


class APIClient:

    def __init__(self, timeout: int = REQUEST_TIMEOUT):
        self.timeout = timeout
        self._closed = False

        self._client = httpx.Client(
            follow_redirects=True,
            max_redirects=HTTP_MAX_REDIRECTS,
            timeout=httpx.Timeout(timeout, connect=10),
            limits=httpx.Limits(
                max_connections=HTTP_MAX_CONNECTIONS,
                max_keepalive_connections=HTTP_MAX_KEEPALIVE,
                keepalive_expiry=HTTP_KEEPALIVE_EXPIRY,
            ),
            headers={"User-Agent": _BROWSER_UA, "Accept": "*/*", "Connection": "keep-alive"},
        )

        self._probe_client = httpx.Client(
            follow_redirects=False,
            timeout=httpx.Timeout(15, connect=8),
            limits=httpx.Limits(
                max_connections=HTTP_PROBE_MAX_CONNECTIONS,
                max_keepalive_connections=HTTP_PROBE_MAX_KEEPALIVE,
                keepalive_expiry=HTTP_KEEPALIVE_EXPIRY,
            ),
            headers={"User-Agent": _BROWSER_UA, "Referer": "https://music.163.com/", "Accept": "*/*"},
        )

        self._cover_cache = LRUCache(COVER_CACHE_SIZE, ttl=COVER_CACHE_TTL)

    def _is_alist_url(self, url: str) -> bool:
        return any(k in url for k in ("10.168.1.248:5244", "115cdn", "alist"))

    @staticmethod
    def _is_audio_content(content_type: str) -> bool:
        return any(t in content_type for t in _AUDIO_CONTENT_TYPES)

    def fetch_wallpaper(self, api_url: str) -> bytes:
        if not _validate_url(api_url):
            raise Exception(f"不合法的壁纸 URL: {api_url}")
        logger.info(f"请求壁纸: {api_url}")
        try:
            with self._client.stream("GET", api_url) as resp:
                resp.raise_for_status()
                cl = resp.headers.get("content-length")
                if cl and int(cl) > MAX_IMAGE_DOWNLOAD_MB * 1024 * 1024:
                    raise Exception(f"壁纸文件过大: {int(cl)/1024/1024:.1f}MB")
                chunks = []
                total = 0
                limit = MAX_IMAGE_DOWNLOAD_MB * 1024 * 1024
                for chunk in resp.iter_bytes(chunk_size=WALLPAPER_CHUNK_SIZE):
                    total += len(chunk)
                    if total > limit:
                        raise Exception(f"壁纸下载超限: >{MAX_IMAGE_DOWNLOAD_MB}MB")
                    chunks.append(chunk)
            data = b"".join(chunks)
            logger.info(f"壁纸获取成功, {total} bytes")
            return data
        except httpx.TimeoutException:
            raise Exception("壁纸请求超时")
        except httpx.HTTPStatusError as e:
            raise Exception(f"壁纸请求失败: HTTP {e.response.status_code}")
        except Exception as e:
            raise Exception(f"壁纸请求失败: {e}")

    def fetch_music_info(self, api_url: str, category: str = "榜单随机歌曲") -> dict:
        if not _validate_url(api_url):
            raise Exception(f"不合法的音乐 API URL: {api_url}")
        params = {}
        if category and category != "榜单随机歌曲":
            params["msg"] = category
        logger.info(f"请求音乐: {api_url} (category: {category})")
        try:
            resp = self._client.get(api_url, params=params)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, dict):
                raise Exception(f"API返回数据格式错误: {type(data)}")
            name = data.get('name', '?')
            nickname = data.get('nickname', '?')
            logger.info(f"音乐: {name} - {nickname}")
            return data
        except httpx.TimeoutException:
            raise Exception("音乐请求超时")
        except httpx.HTTPStatusError as e:
            raise Exception(f"音乐请求失败: HTTP {e.response.status_code}")
        except Exception as e:
            logger.error(f"音乐API异常: {e}")
            raise Exception(f"音乐请求失败: {e}")

    def resolve_mp3_url(self, mp3url: str) -> str | None:
        if not mp3url:
            return None
        logger.debug(f"解析MP3: {mp3url[:80]}...")
        is_alist = self._is_alist_url(mp3url)
        extra = self._alist_headers() if is_alist else self._music_headers()

        try:
            resp = self._probe_client.get(mp3url, headers=extra)

            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("location", "")
                if not location or "404" in location:
                    return None
                return self._follow_to_final(location, is_alist)

            if resp.status_code == 200:
                return self._validate_audio_response(resp, mp3url)

            if resp.status_code == 403:
                return self._follow_to_final(mp3url, is_alist=True)

            logger.debug(f"MP3: HTTP {resp.status_code}")
            return None
        except (httpx.TimeoutException, Exception) as e:
            logger.warning(f"MP3 探测异常: {e}, 尝试备用")
            return self._follow_to_final(mp3url, is_alist=True)

    def _validate_audio_response(self, resp, original_url: str) -> str | None:
        content_type = resp.headers.get("content-type", "")
        final_url = str(resp.url)
        if "404" in final_url:
            return None
        if self._is_audio_content(content_type):
            return original_url
        if "text/html" in content_type:
            return None
        return original_url

    def _follow_to_final(self, url: str, is_alist: bool = False) -> str | None:
        """[#3] 流式检测 — 只读前 512 字节判断内容，不加载整个响应体"""
        try:
            extra = self._alist_headers() if is_alist else {}
            with self._client.stream("GET", url, headers=extra) as resp:
                final_url = str(resp.url)
                if "404" in final_url:
                    return None

                if resp.status_code == 200:
                    ct = resp.headers.get("content-type", "")
                    if "text/html" in ct:
                        head_text = ""
                        for chunk in resp.iter_bytes(chunk_size=512):
                            head_text = chunk.decode("utf-8", errors="ignore")
                            break
                        if "404" in head_text or "not found" in head_text.lower():
                            return None
                    return final_url

                if resp.status_code == 403:
                    logger.debug(f"跟随后 403, 返回: {final_url[:60]}")
                    return final_url
                return None
        except Exception as e:
            logger.warning(f"跟随重定向失败: {e}")
            return None

    @staticmethod
    def _alist_headers() -> dict:
        return {"Referer": "http://10.168.1.248:5244/", "Origin": "http://10.168.1.248:5244"}

    @staticmethod
    def _music_headers() -> dict:
        return {"Referer": "https://music.163.com/"}

    def download_image(self, url: str) -> bytes | None:
        cached = self._cover_cache.get(url)
        if cached is not None:
            return cached
        try:
            resp = self._client.get(url)
            resp.raise_for_status()
            data = resp.content
            if len(data) <= MAX_IMAGE_DOWNLOAD_MB * 1024 * 1024:
                self._cover_cache.put(url, data)
            return data
        except Exception as e:
            logger.error(f"图片下载失败: {e}")
            return None

    def close(self):
        if self._closed:
            return
        self._closed = True
        for c in (self._client, self._probe_client):
            try:
                c.close()
            except Exception:
                pass
        logger.info(f"API 客户端已关闭 (封面缓存: {self._cover_cache.stats})")
        self._cover_cache.clear()
