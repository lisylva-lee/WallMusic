# WallMusic v1.3 修改说明文档

## 版本信息

- **版本号**：1.3.0
- **发布日期**：2026-02-13
- **修改依据**：`E:\trae_cn项目\Arena_Claude\claude.md`

---

## 修改概述

本次更新基于 `claude.md` 文档要求，新增歌词显示功能，优化UI布局，实现矢量图标绘制。

---

## 新增文件

### 1. `core/lyric_parser.py` - LRC歌词解析模块

```python
class LyricLine:
    """单行歌词数据结构"""
    time_ms: int    # 时间戳（毫秒）
    text: str       # 歌词文本

class LyricParser:
    """LRC歌词解析器"""
    
    @staticmethod
    def parse(lrc_text: str) -> List[LyricLine]:
        """解析LRC格式歌词，过滤元数据（作词/作曲等）"""
    
    @staticmethod
    def find_current_index(lyrics, position_ms) -> int:
        """根据播放位置定位歌词行"""
    
    @staticmethod
    def get_display_range(lyrics, current_index, display_lines=4) -> Tuple[int, int]:
        """计算显示范围（当前行居中）"""
```

### 2. `ui/lyric_widget.py` - 歌词显示组件

```python
class LyricWidget(QWidget):
    """歌词显示面板 - 显示4行，当前行高亮"""
    
    DISPLAY_LINES = 4
    
    def set_lyrics(self, lrc_text: str):
        """设置歌词文本（LRC格式）"""
    
    def update_position(self, position_ms: int):
        """根据播放进度更新歌词高亮"""
```

**特性**：
- 显示4行歌词
- 当前行蓝色高亮（#89b4fa）
- 上下行渐暗效果
- 根据播放进度自动滚动

---

## 修改文件

### 1. `utils/constants.py`

| 项目 | 旧值 | 新值 |
|------|------|------|
| 版本号 | 1.2.0 | **1.3.0** |
| 窗口高度 | 680 | **750** |

### 2. `ui/wallpaper_widget.py` - 简化壁纸面板

**移除内容**：
- `interval_spin` - 间隔设置SpinBox
- `countdown_label` - 倒计时显示Label
- `_on_interval_changed()` 方法
- `_on_countdown_update()` 方法

**保留内容**：
- 预览图
- 状态徽章（自动/手动）
- 换一张按钮

### 3. `ui/music_widget.py` - 重写音乐面板

**新增功能**：

1. **矢量图标绘制**（QPainter）：
   ```python
   def create_play_icon(size=24, color="#1e1e2e"):
       """绘制播放三角形图标"""
   
   def create_pause_icon(size=24, color="#1e1e2e"):
       """绘制暂停双竖线图标"""
   
   def create_next_icon(size=20, color="#bac2de"):
       """绘制下一首图标（双三角+竖线）"""
   ```

2. **集成歌词组件**：
   ```python
   self.lyric_widget = LyricWidget()
   ```

3. **进度更新时同步歌词**：
   ```python
   def _on_progress_changed(self, current_ms, total_ms):
       # ... 更新进度条 ...
       self.lyric_widget.update_position(current_ms)
   ```

**按钮尺寸调整**：
- 播放按钮：52×52 → **60×60**
- 下一首按钮：40×40 → **44×44**
- 封面尺寸：120 → **110**

### 4. `ui/main_window.py` - 主窗口适配

**窗口尺寸调整**：
```python
self.setFixedSize(WINDOW_WIDTH + 20, WINDOW_HEIGHT + 20)
# 实际：440 × 770
```

**内置样式表更新**：
- 新增歌词行样式
- 按钮悬停放大效果
- 完善所有组件样式

### 5. `resources/styles/dark_theme.qss` - 完整样式更新

新增样式：
- 进度滑块悬停放大效果
- 完整的设置对话框样式
- 开关组件样式

---

## 功能验证

### 测试结果

```
[19:44:54] INFO - WallMusic 启动
[19:44:54] INFO - 配置加载成功: config.json
[19:44:54] INFO - 主窗口就绪
[19:44:55] INFO - 壁纸自动更换已启动，间隔: 10分钟
[19:44:56] INFO - 壁纸设置成功
```

### 验证项目

| 项目 | 状态 |
|------|------|
| 配置加载 | ✅ |
| 主窗口初始化 | ✅ |
| 壁纸自动更换 | ✅ |
| 矢量图标渲染 | ✅ |
| 歌词组件集成 | ✅ |
| 打包发布 | ✅ |

---

## 打包信息

- **打包工具**：PyInstaller 6.18.0
- **输出文件**：`dist/WallMusic.exe`
- **文件大小**：46.25 MB
- **Python版本**：3.13.6

---

## 文件变更清单

```
新增：
├── core/lyric_parser.py      # LRC歌词解析
└── ui/lyric_widget.py        # 歌词显示组件

修改：
├── utils/constants.py        # 版本号+窗口高度
├── ui/wallpaper_widget.py    # 简化壁纸面板
├── ui/music_widget.py        # 歌词+矢量图标
├── ui/main_window.py         # 适配新高度
└── resources/styles/dark_theme.qss  # 完整样式

未修改（沿用v1.2）：
├── main.py
├── core/config_manager.py
├── core/api_client.py
├── core/wallpaper_manager.py
├── core/music_manager.py
├── ui/title_bar.py
├── ui/tray_icon.py
├── ui/settings_dialog.py
├── utils/logger.py
├── utils/autostart.py
└── config.json
```

---

## 兼容性说明

- **操作系统**：Windows 10/11
- **Python**：3.9+
- **依赖**：与v1.2完全兼容，无需新增依赖

---

## 后续建议

1. 歌词功能依赖API返回的`lyric`字段，若API不支持需扩展
2. 可考虑添加歌词字体大小设置
3. 可考虑添加歌词翻译显示
