"""本地音乐数据库管理"""

import sqlite3
from typing import Optional, List, Dict
from utils.logger import logger
from core.lyric_parser import LyricParser


class LocalMusicDB:
    """SQLite 本地音乐数据库"""

    def __init__(self, db_path: str = "music.db"):
        self.db_path = db_path
        self._conn = None
        self._ensure_db()

    def _ensure_db(self):
        try:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA busy_timeout=5000")

            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS songs (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    name        TEXT NOT NULL,
                    mp3url      TEXT NOT NULL UNIQUE,
                    lyrics      TEXT DEFAULT '',
                    artist      TEXT DEFAULT '',
                    duration    TEXT DEFAULT '',
                    play_count  INTEGER DEFAULT 0,
                    last_played TIMESTAMP DEFAULT NULL,
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            self._conn.commit()

            count = self._conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
            logger.info(f"本地音乐库: {self.db_path} ({count} 首)")

        except Exception as e:
            logger.error(f"数据库初始化失败: {e}")
            self._conn = None

    @property
    def is_available(self) -> bool:
        if not self._conn:
            return False
        try:
            return self._conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0] > 0
        except Exception:
            return False

    @property
    def song_count(self) -> int:
        if not self._conn:
            return 0
        try:
            return self._conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
        except Exception:
            return 0

    def _row_to_dict(self, row) -> Dict:
        """
        将数据库行转为标准歌曲字典

        关键：歌词字段统一用 "lyric" 键（与API返回一致）
        """
        raw_lyrics = row["lyrics"] or ""

        normalized = LyricParser.normalize_lyrics(raw_lyrics)

        lyric_preview = normalized[:80] if normalized else "(空)"
        logger.debug(f"歌词预览 [{row['name']}]: {lyric_preview}")

        return {
            "id": row["id"],
            "name": row["name"] or "未知歌曲",
            "mp3url": row["mp3url"] or "",
            "lyric": normalized,
            "nickname": row["artist"] or "",
            "artistsname": row["artist"] or "",
            "duration": row["duration"] or "",
            "content": "",
            "picurl": "",
            "_source": "local"
        }

    def get_random_song(self) -> Optional[Dict]:
        if not self._conn:
            return None
        try:
            row = self._conn.execute("""
                SELECT id, name, mp3url, lyrics, artist, duration
                FROM songs
                ORDER BY play_count ASC, RANDOM()
                LIMIT 1
            """).fetchone()
            return self._row_to_dict(row) if row else None
        except Exception as e:
            logger.error(f"随机获取歌曲失败: {e}")
            return None

    def get_random_song_exclude(self, exclude_id: int = None) -> Optional[Dict]:
        if not self._conn:
            return None
        try:
            if exclude_id is not None and self.song_count > 1:
                row = self._conn.execute("""
                    SELECT id, name, mp3url, lyrics, artist, duration
                    FROM songs WHERE id != ?
                    ORDER BY play_count ASC, RANDOM()
                    LIMIT 1
                """, (exclude_id,)).fetchone()
            else:
                row = self._conn.execute("""
                    SELECT id, name, mp3url, lyrics, artist, duration
                    FROM songs
                    ORDER BY play_count ASC, RANDOM()
                    LIMIT 1
                """).fetchone()
            return self._row_to_dict(row) if row else None
        except Exception as e:
            logger.error(f"获取歌曲失败: {e}")
            return None

    def mark_played(self, song_id: int):
        if not self._conn:
            return
        try:
            self._conn.execute("""
                UPDATE songs
                SET play_count = play_count + 1,
                    last_played = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (song_id,))
            self._conn.commit()
        except Exception as e:
            logger.error(f"更新播放记录失败: {e}")

    def add_song(self, name: str, mp3url: str, lyrics: str = "",
                 artist: str = "", duration: str = "") -> bool:
        if not self._conn:
            return False
        try:
            self._conn.execute("""
                INSERT OR IGNORE INTO songs (name, mp3url, lyrics, artist, duration)
                VALUES (?, ?, ?, ?, ?)
            """, (name, mp3url, lyrics, artist, duration))
            self._conn.commit()
            return True
        except Exception as e:
            logger.error(f"添加歌曲失败: {e}")
            return False

    def add_songs_batch(self, songs: List[Dict]) -> int:
        if not self._conn:
            return 0
        try:
            cursor = self._conn.executemany("""
                INSERT OR IGNORE INTO songs (name, mp3url, lyrics, artist, duration)
                VALUES (:name, :mp3url, :lyrics, :artist, :duration)
            """, songs)
            self._conn.commit()
            return cursor.rowcount
        except Exception as e:
            logger.error(f"批量添加失败: {e}")
            return 0

    def remove_song(self, song_id: int) -> bool:
        if not self._conn:
            return False
        try:
            self._conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
            self._conn.commit()
            return True
        except Exception:
            return False

    def search(self, keyword: str, limit: int = 20) -> List[Dict]:
        if not self._conn:
            return []
        try:
            rows = self._conn.execute("""
                SELECT id, name, mp3url, artist, duration
                FROM songs
                WHERE name LIKE ? OR artist LIKE ?
                LIMIT ?
            """, (f"%{keyword}%", f"%{keyword}%", limit)).fetchall()
            return [dict(row) for row in rows]
        except Exception:
            return []

    def get_all_songs(self) -> List[Dict]:
        if not self._conn:
            return []
        try:
            rows = self._conn.execute("""
                SELECT id, name, artist, duration, play_count
                FROM songs ORDER BY name
            """).fetchall()
            return [dict(row) for row in rows]
        except Exception:
            return []

    def close(self):
        if self._conn:
            try:
                self._conn.close()
                logger.info("本地音乐数据库已关闭")
            except Exception:
                pass
