"""API客户端 - 连接池 + 封面缓存 + MP3解析(Alist兼容)"""

import httpx
from collections import OrderedDict
from utils.logger import logger
from utils.constants import REQUEST_TIMEOUT, COVER_CACHE_SIZE


class LRUCache:
    def __init__(self, capacity: int):
        self._cache = OrderedDict()
        self._capacity = capacity

    def get(self, key: str):
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        return None

    def put(self, key: str, value):
        if key in self._cache:
            self._cache.move_to_end(key)
        else:
            if len(self._cache) >= self._capacity:
                self._cache.popitem(last=False)
        self._cache[key] = value

    def clear(self):
        self._cache.clear()


_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


class APIClient:
    """API请求客户端"""

    def __init__(self, timeout: int = REQUEST_TIMEOUT):
        self.timeout = timeout

        self._client = httpx.Client(
            follow_redirects=True,
            timeout=httpx.Timeout(timeout, connect=10),
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
                keepalive_expiry=30
            ),
            headers={"User-Agent": _BROWSER_UA}
        )

        self._mp3_client = httpx.Client(
            follow_redirects=False,
            timeout=httpx.Timeout(15, connect=8),
            limits=httpx.Limits(
                max_connections=5,
                max_keepalive_connections=3,
                keepalive_expiry=30
            ),
            headers={
                "User-Agent": _BROWSER_UA,
                "Referer": "https://music.163.com/",
                "Accept": "*/*",
            }
        )

        self._alist_client = httpx.Client(
            follow_redirects=True,
            timeout=httpx.Timeout(30, connect=15),
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10,
                keepalive_expiry=60
            ),
            headers={
                "User-Agent": _BROWSER_UA,
                "Referer": "http://10.168.1.248:5244/",
                "Origin": "http://10.168.1.248:5244",
                "Accept": "*/*",
                "Connection": "keep-alive",
            }
        )

        self._redirect_client = httpx.Client(
            follow_redirects=True,
            timeout=httpx.Timeout(15, connect=8),
            limits=httpx.Limits(
                max_connections=5,
                max_keepalive_connections=3,
                keepalive_expiry=30
            ),
            headers={
                "User-Agent": _BROWSER_UA,
                "Accept": "*/*",
            }
        )

        self._cover_cache = LRUCache(COVER_CACHE_SIZE)

    def fetch_wallpaper(self, api_url: str) -> bytes:
        logger.info(f"请求壁纸: {api_url}")
        try:
            resp = self._client.get(api_url)
            resp.raise_for_status()
            data = resp.content
            logger.info(f"壁纸获取成功, {len(data)} bytes")
            return data
        except httpx.TimeoutException:
            raise Exception("壁纸请求超时")
        except httpx.HTTPStatusError as e:
            raise Exception(f"壁纸请求失败: HTTP {e.response.status_code}")
        except Exception as e:
            raise Exception(f"壁纸请求失败: {e}")

    def fetch_music_info(self, api_url: str, category: str = "榜单随机歌曲") -> dict:
        params = {}
        if category and category != "榜单随机歌曲":
            params["msg"] = category

        logger.info(f"请求音乐: {api_url}")
        try:
            resp = self._client.get(api_url, params=params)
            resp.raise_for_status()
            data = resp.json()
            logger.info(f"音乐: {data.get('name', '?')} - {data.get('nickname', '?')}")
            return data
        except httpx.TimeoutException:
            raise Exception("音乐请求超时")
        except httpx.HTTPStatusError as e:
            raise Exception(f"音乐请求失败: HTTP {e.response.status_code}")
        except Exception as e:
            raise Exception(f"音乐请求失败: {e}")

    def resolve_mp3_url(self, mp3url: str) -> str | None:
        if not mp3url:
            return None

        logger.debug(f"解析MP3: {mp3url[:80]}...")

        if "10.168.1.248:5244" in mp3url or "115cdn" in mp3url or "alist" in mp3url.lower():
            client = self._alist_client
        else:
            client = self._mp3_client

        try:
            resp = client.get(mp3url)

            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("location", "")
                if not location or "404" in location:
                    logger.debug("MP3解析: 重定向到404")
                    return None
                final_url = self._follow_redirects(location)
                if final_url:
                    logger.debug(f"MP3解析成功: {final_url[:60]}...")
                    return final_url
                return None

            if resp.status_code == 200:
                content_type = resp.headers.get("content-type", "")
                final_url = str(resp.url)
                if "404" in final_url:
                    logger.debug("MP3解析: URL含404")
                    return None
                if any(t in content_type for t in ["audio", "mpeg", "octet-stream", "mp4"]):
                    logger.debug("MP3解析: 原地址即真实地址")
                    return mp3url
                if "text/html" in content_type:
                    logger.debug("MP3解析: 返回HTML")
                    return None
                return mp3url

            if resp.status_code == 403:
                logger.debug("MP3解析: 403，尝试跟随重定向方式")
                return self._resolve_with_follow(mp3url)

            logger.debug(f"MP3解析: HTTP {resp.status_code}")
            return None

        except httpx.TimeoutException:
            logger.warning("MP3解析超时，尝试备用方式")
            return self._resolve_with_follow(mp3url)
        except Exception as e:
            logger.warning(f"MP3解析异常: {e}，尝试备用方式")
            return self._resolve_with_follow(mp3url)

    def _follow_redirects(self, url: str) -> str | None:
        try:
            resp = self._redirect_client.get(url)
            final_url = str(resp.url)
            if "404" in final_url:
                return None
            if resp.status_code == 200:
                content_type = resp.headers.get("content-type", "")
                if "text/html" in content_type and "404" in resp.text[:200]:
                    return None
                return final_url
            if resp.status_code == 403:
                logger.debug(f"跟随重定向后403，返回最终URL: {final_url[:60]}")
                return final_url
            return None
        except Exception as e:
            logger.debug(f"跟随重定向失败: {e}")
            return None

    def _resolve_with_follow(self, mp3url: str) -> str | None:
        try:
            resp = self._alist_client.get(mp3url)
            final_url = str(resp.url)
            if "404" in final_url:
                return None
            if resp.status_code == 200:
                content_type = resp.headers.get("content-type", "")
                if "text/html" in content_type:
                    body_start = resp.text[:500] if resp.text else ""
                    if "404" in body_start or "not found" in body_start.lower():
                        return None
                return final_url
            if resp.status_code == 403:
                logger.debug(f"备用解析403，仍返回URL: {final_url[:60]}")
                return final_url
            return None
        except Exception as e:
            logger.warning(f"备用MP3解析也失败: {e}")
            return mp3url

    def download_image(self, url: str) -> bytes | None:
        cached = self._cover_cache.get(url)
        if cached:
            return cached
        try:
            resp = self._client.get(url)
            resp.raise_for_status()
            data = resp.content
            self._cover_cache.put(url, data)
            return data
        except Exception as e:
            logger.error(f"图片下载失败: {e}")
            return None

    def close(self):
        for client in [self._client, self._mp3_client, self._redirect_client, self._alist_client]:
            try:
                client.close()
            except Exception:
                pass
        self._cover_cache.clear()
        logger.info("API客户端已关闭")
