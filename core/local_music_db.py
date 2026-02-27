"""本地音乐数据库 - 播放列表支持 + 增强搜索 + 错误处理增强"""

import os
import random
import sqlite3
import threading
from typing import Optional, List, Dict
from PyQt6.QtCore import pyqtSignal, QObject
from utils.logger import logger
from core.lyric_parser import LyricParser
from utils.constants import DB_CACHE_SIZE_KB, DB_MMAP_SIZE, DB_BUSY_TIMEOUT


class LocalMusicDB(QObject):

    playlist_updated = pyqtSignal()

    def __init__(self, db_path: str = "music.db"):
        super().__init__()  # 正确调用父类QObject的初始化
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None
        self._closed = False
        self._write_lock = threading.Lock()
        self._song_count_cache: Optional[int] = None
        self._playlist_count_cache: Optional[int] = None
        self._init_error: Optional[str] = None
        self._ensure_db()

    def _ensure_db(self):
        try:
            abs_path = os.path.abspath(self.db_path)
            logger.info(f"初始化数据库: {abs_path}")

            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row

            for p in [
                "PRAGMA journal_mode=WAL",
                f"PRAGMA busy_timeout={DB_BUSY_TIMEOUT}",
                f"PRAGMA cache_size=-{DB_CACHE_SIZE_KB}",
                f"PRAGMA mmap_size={DB_MMAP_SIZE}",
                "PRAGMA temp_store=MEMORY",
                "PRAGMA synchronous=NORMAL",
                "PRAGMA foreign_keys=ON",
            ]:
                self._conn.execute(p)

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

            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS playlist (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    song_id  INTEGER NOT NULL,
                    position INTEGER DEFAULT 0,
                    category_id INTEGER DEFAULT 1,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (song_id) REFERENCES songs(id) ON DELETE CASCADE,
                    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
                    UNIQUE(song_id, category_id)
                )
            """)

            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS categories (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    name     TEXT NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            self._migrate_playlist_table()

            for idx_sql in [
                "CREATE INDEX IF NOT EXISTS idx_songs_name ON songs(name)",
                "CREATE INDEX IF NOT EXISTS idx_songs_artist ON songs(artist)",
                "CREATE INDEX IF NOT EXISTS idx_songs_play_count ON songs(play_count)",
                "CREATE INDEX IF NOT EXISTS idx_songs_name_artist ON songs(name, artist)",
                "CREATE INDEX IF NOT EXISTS idx_playlist_song ON playlist(song_id)",
                "CREATE INDEX IF NOT EXISTS idx_playlist_pos ON playlist(position)",
                "CREATE INDEX IF NOT EXISTS idx_playlist_category ON playlist(category_id)",
            ]:
                self._conn.execute(idx_sql)

            self._conn.commit()

            self._ensure_default_category()

            count = self._conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
            self._song_count_cache = count
            pl_count = self._conn.execute("SELECT COUNT(*) FROM playlist").fetchone()[0]
            self._playlist_count_cache = pl_count

            logger.info(f"数据库初始化成功: {abs_path} (歌曲: {count}, 播放列表: {pl_count})")

        except sqlite3.Error as e:
            self._init_error = f"SQLite错误: {e}"
            logger.error(f"数据库初始化失败 (SQLite): {e}")
            self._conn = None
        except Exception as e:
            self._init_error = f"未知错误: {e}"
            logger.error(f"数据库初始化失败 (未知): {e}")
            self._conn = None

    @property
    def is_available(self) -> bool:
        if self._conn is None:
            return False
        return self.song_count > 0

    @property
    def init_error(self) -> Optional[str]:
        return self._init_error

    @property
    def song_count(self) -> int:
        if self._song_count_cache is not None:
            return self._song_count_cache
        if not self._conn:
            return 0
        try:
            count = self._conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
            self._song_count_cache = count
            return count
        except Exception as e:
            logger.error(f"获取歌曲数量失败: {e}")
            return 0

    def _invalidate_song_cache(self):
        self._song_count_cache = None

    def _invalidate_playlist_cache(self):
        self._playlist_count_cache = None
        self.playlist_updated.emit()

    def _migrate_playlist_table(self):
        if not self._conn:
            return
        try:
            cursor = self._conn.execute("PRAGMA table_info(playlist)")
            columns = [row[1] for row in cursor.fetchall()]
            if "category_id" not in columns:
                logger.info("迁移数据库: 添加 category_id 列")
                self._conn.execute("ALTER TABLE playlist ADD COLUMN category_id INTEGER DEFAULT 1")
                self._conn.commit()
                logger.info("数据库迁移完成")
        except Exception as e:
            logger.warning(f"数据库迁移检查失败: {e}")

    def _row_to_dict(self, row) -> Dict:
        raw_lyrics = row["lyrics"] or ""
        normalized = LyricParser.normalize_lyrics(raw_lyrics)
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
        return self.get_random_song_exclude(None)

    def get_random_song_exclude(self, exclude_id: int = None) -> Optional[Dict]:
        if not self._conn:
            logger.warning("数据库连接不可用")
            return None
        try:
            count = self.song_count
            if count == 0:
                logger.warning("数据库中没有歌曲")
                return None

            if count == 1:
                if exclude_id is None:
                    row = self._conn.execute(
                        "SELECT id, name, mp3url, lyrics, artist, duration FROM songs LIMIT 1"
                    ).fetchone()
                    return self._row_to_dict(row) if row else None
                else:
                    logger.debug("只有一首歌曲且已被排除")
                    return None

            min_pc = self._conn.execute("SELECT MIN(play_count) FROM songs").fetchone()[0] or 0

            where_parts = ["play_count <= ?"]
            params: list = [min_pc + 1]

            if exclude_id is not None:
                where_parts.append("id != ?")
                params.append(exclude_id)

            where_clause = " AND ".join(where_parts)

            eligible = self._conn.execute(
                f"SELECT COUNT(*) FROM songs WHERE {where_clause}", params
            ).fetchone()[0]

            if eligible == 0:
                where_parts2 = ["1=1"]
                params2: list = []
                if exclude_id is not None:
                    where_parts2.append("id != ?")
                    params2.append(exclude_id)
                where_clause2 = " AND ".join(where_parts2)
                total = self._conn.execute(
                    f"SELECT COUNT(*) FROM songs WHERE {where_clause2}", params2
                ).fetchone()[0]
                if total == 0:
                    return None
                offset = random.randint(0, total - 1)
                row = self._conn.execute(
                    f"SELECT id, name, mp3url, lyrics, artist, duration "
                    f"FROM songs WHERE {where_clause2} LIMIT 1 OFFSET ?",
                    params2 + [offset]
                ).fetchone()
            else:
                offset = random.randint(0, eligible - 1)
                row = self._conn.execute(
                    f"SELECT id, name, mp3url, lyrics, artist, duration "
                    f"FROM songs WHERE {where_clause} LIMIT 1 OFFSET ?",
                    params + [offset]
                ).fetchone()

            if row is None:
                logger.warning("随机获取歌曲返回空结果")
                return None

            return self._row_to_dict(row)
        except Exception as e:
            logger.error(f"获取歌曲失败: {e}")
            return None

    def mark_played(self, song_id: int):
        if not self._conn:
            return
        with self._write_lock:
            try:
                self._conn.execute(
                    "UPDATE songs SET play_count = play_count + 1, "
                    "last_played = CURRENT_TIMESTAMP WHERE id = ?",
                    (song_id,))
                self._conn.commit()
            except Exception as e:
                logger.error(f"更新播放记录失败: {e}")

    def add_song(self, name, mp3url, lyrics="", artist="", duration="") -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                self._conn.execute(
                    "INSERT OR IGNORE INTO songs (name, mp3url, lyrics, artist, duration) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (name, mp3url, lyrics, artist, duration))
                self._conn.commit()
                self._invalidate_song_cache()
                return True
            except Exception as e:
                logger.error(f"添加歌曲失败: {e}")
                return False

    def add_songs_batch(self, songs: List[Dict]) -> int:
        if not self._conn:
            return 0
        with self._write_lock:
            try:
                cursor = self._conn.executemany(
                    "INSERT OR IGNORE INTO songs (name, mp3url, lyrics, artist, duration) "
                    "VALUES (:name, :mp3url, :lyrics, :artist, :duration)", songs)
                self._conn.commit()
                self._invalidate_song_cache()
                return cursor.rowcount
            except Exception as e:
                logger.error(f"批量添加失败: {e}")
                return 0

    def remove_song(self, song_id: int) -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                self._conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
                self._conn.commit()
                self._invalidate_song_cache()
                self._invalidate_playlist_cache()
                return True
            except Exception as e:
                logger.error(f"删除歌曲失败: {e}")
                return False

    def search_full(self, keyword: str, limit: int = 50) -> List[Dict]:
        if not self._conn or not keyword.strip():
            return []
        try:
            kw = f"%{keyword.strip()}%"
            rows = self._conn.execute("""
                SELECT id, name, mp3url, lyrics, artist, duration
                FROM songs
                WHERE name LIKE ? OR artist LIKE ?
                ORDER BY play_count DESC, name ASC
                LIMIT ?
            """, (kw, kw, limit)).fetchall()
            return [self._row_to_dict(row) for row in rows]
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

    def search(self, keyword: str, limit: int = 20) -> List[Dict]:
        if not self._conn:
            return []
        try:
            kw = f"%{keyword.strip()}%"
            rows = self._conn.execute("""
                SELECT id, name, mp3url, artist, duration
                FROM songs WHERE name LIKE ? OR artist LIKE ?
                LIMIT ?
            """, (kw, kw, limit)).fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

    def get_all_songs(self) -> List[Dict]:
        if not self._conn:
            return []
        try:
            rows = self._conn.execute(
                "SELECT id, name, artist, duration, play_count FROM songs ORDER BY name"
            ).fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取所有歌曲失败: {e}")
            return []

    def get_song_by_id(self, song_id: int) -> Optional[Dict]:
        if not self._conn:
            return None
        try:
            row = self._conn.execute(
                "SELECT id, name, mp3url, lyrics, artist, duration FROM songs WHERE id = ?",
                (song_id,)
            ).fetchone()
            return self._row_to_dict(row) if row else None
        except Exception as e:
            logger.error(f"获取歌曲失败: {e}")
            return None

    @property
    def playlist_count(self) -> int:
        if self._playlist_count_cache is not None:
            return self._playlist_count_cache
        if not self._conn:
            return 0
        try:
            c = self._conn.execute("SELECT COUNT(*) FROM playlist").fetchone()[0]
            self._playlist_count_cache = c
            return c
        except Exception:
            return 0

    def playlist_add(self, song_id: int, category_id: int = 1) -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                max_pos = self._conn.execute(
                    "SELECT COALESCE(MAX(position), 0) FROM playlist WHERE category_id = ?",
                    (category_id,)
                ).fetchone()[0]
                self._conn.execute(
                    "INSERT OR IGNORE INTO playlist (song_id, position, category_id) VALUES (?, ?, ?)",
                    (song_id, max_pos + 1, category_id))
                self._conn.commit()
                self._invalidate_playlist_cache()
                return True
            except Exception as e:
                logger.error(f"添加到播放列表失败: {e}")
                return False

    def playlist_remove(self, song_id: int) -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                self._conn.execute("DELETE FROM playlist WHERE song_id = ?", (song_id,))
                self._conn.commit()
                self._invalidate_playlist_cache()
                return True
            except Exception as e:
                logger.error(f"从播放列表移除失败: {e}")
                return False

    def playlist_contains(self, song_id: int, category_id: int = None) -> bool:
        if not self._conn:
            return False
        try:
            if category_id is not None:
                row = self._conn.execute(
                    "SELECT 1 FROM playlist WHERE song_id = ? AND category_id = ? LIMIT 1",
                    (song_id, category_id)
                ).fetchone()
            else:
                row = self._conn.execute(
                    "SELECT 1 FROM playlist WHERE song_id = ? LIMIT 1", (song_id,)
                ).fetchone()
            return row is not None
        except Exception:
            return False

    def playlist_get_all(self) -> List[Dict]:
        if not self._conn:
            return []
        try:
            rows = self._conn.execute("""
                SELECT s.id, s.name, s.mp3url, s.lyrics, s.artist, s.duration
                FROM playlist p
                JOIN songs s ON p.song_id = s.id
                ORDER BY p.position ASC
            """).fetchall()
            return [self._row_to_dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取播放列表失败: {e}")
            return []

    def playlist_clear(self) -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                self._conn.execute("DELETE FROM playlist")
                self._conn.commit()
                self._invalidate_playlist_cache()
                return True
            except Exception as e:
                logger.error(f"清空播放列表失败: {e}")
                return False

    def playlist_add_batch(self, song_ids: List[int], category_id: int = 1) -> int:
        if not self._conn or not song_ids:
            return 0
        with self._write_lock:
            try:
                max_pos = self._conn.execute(
                    "SELECT COALESCE(MAX(position), 0) FROM playlist WHERE category_id = ?",
                    (category_id,)
                ).fetchone()[0]
                added = 0
                for i, sid in enumerate(song_ids):
                    try:
                        self._conn.execute(
                            "INSERT OR IGNORE INTO playlist (song_id, position, category_id) VALUES (?, ?, ?)",
                            (sid, max_pos + i + 1, category_id))
                        added += 1
                    except sqlite3.IntegrityError:
                        pass
                self._conn.commit()
                self._invalidate_playlist_cache()
                return added
            except Exception as e:
                logger.error(f"批量添加播放列表失败: {e}")
                return 0

    def _ensure_default_category(self):
        if not self._conn:
            return
        try:
            count = self._conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
            if count == 0:
                self._conn.execute("INSERT INTO categories (name) VALUES (?)", ("默认",))
                self._conn.commit()
                logger.info("创建默认分类")
        except Exception as e:
            logger.error(f"创建默认分类失败: {e}")

    def get_all_categories(self) -> List[Dict]:
        if not self._conn:
            return []
        try:
            rows = self._conn.execute("""
                SELECT id, name, created_at
                FROM categories
                ORDER BY id ASC
            """).fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取分类失败: {e}")
            return []

    def create_category(self, name: str) -> bool:
        if not self._conn or not name.strip():
            return False
        with self._write_lock:
            try:
                self._conn.execute(
                    "INSERT OR IGNORE INTO categories (name) VALUES (?)",
                    (name.strip(),)
                )
                self._conn.commit()
                return True
            except Exception as e:
                logger.error(f"创建分类失败: {e}")
                return False

    def delete_category(self, category_id: int) -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                self._conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
                self._conn.commit()
                self._invalidate_playlist_cache()
                return True
            except Exception as e:
                logger.error(f"删除分类失败: {e}")
                return False

    def rename_category(self, category_id: int, new_name: str) -> bool:
        if not self._conn or not new_name.strip():
            return False
        with self._write_lock:
            try:
                self._conn.execute(
                    "UPDATE categories SET name = ? WHERE id = ?",
                    (new_name.strip(), category_id)
                )
                self._conn.commit()
                return True
            except Exception as e:
                logger.error(f"重命名分类失败: {e}")
                return False

    def playlist_get_by_category(self, category_id: int) -> List[Dict]:
        if not self._conn:
            return []
        try:
            rows = self._conn.execute("""
                SELECT s.id, s.name, s.mp3url, s.lyrics, s.artist, s.duration
                FROM playlist p
                JOIN songs s ON p.song_id = s.id
                WHERE p.category_id = ?
                ORDER BY p.position ASC
            """, (category_id,)).fetchall()
            return [self._row_to_dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取分类播放列表失败: {e}")
            return []

    def playlist_add_to_category(self, song_id: int, category_id: int) -> bool:
        return self.playlist_add(song_id, category_id)

    def playlist_count_by_category(self, category_id: int) -> int:
        if not self._conn:
            return 0
        try:
            return self._conn.execute(
                "SELECT COUNT(*) FROM playlist WHERE category_id = ?",
                (category_id,)
            ).fetchone()[0]
        except Exception:
            return 0

    def playlist_clear_by_category(self, category_id: int) -> bool:
        if not self._conn:
            return False
        with self._write_lock:
            try:
                self._conn.execute(
                    "DELETE FROM playlist WHERE category_id = ?",
                    (category_id,)
                )
                self._conn.commit()
                self._invalidate_playlist_cache()
                return True
            except Exception as e:
                logger.error(f"清空分类播放列表失败: {e}")
                return False

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._conn:
            try:
                self._conn.execute("PRAGMA optimize")
                self._conn.close()
                logger.info("本地音乐数据库已关闭")
            except Exception:
                pass
            finally:
                self._conn = None
