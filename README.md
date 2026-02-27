# WallMusic

一个精美的桌面壁纸 & 音乐播放器，支持在线随机音乐和本地音乐库。

## 功能特性

### 🖼 壁纸功能
- 自动获取随机壁纸（支持自定义 API）
- 自动更换壁纸（可设置间隔时间）
- 本地缓存壁纸管理

### 🎵 音乐功能
- **双音乐源支持**
  - 在线 API：随机获取网易云音乐
  - 本地音乐库：SQLite 数据库管理本地歌曲
- 歌词同步显示（支持多种 LRC 格式）
- 播放控制：播放/暂停、上一首、下一首
- 音量调节、进度拖动
- 预加载下一首，无缝切换

### ⚙️ 其他功能
- 开机自动启动
- 最小化到系统托盘
- 深色主题界面
- 自动重试机制

## 截图

![WallMusic Screenshot](resources/icons/app.png)

## 安装

### 方式一：直接运行（开发模式）

1. 克隆仓库
```bash
git clone https://github.com/lisylva-lee/WallMusic.git
cd WallMusic
```

2. 安装依赖
```bash
pip install -r requirements.txt
```

3. 运行程序
```bash
python main.py
```

### 方式二：打包为 EXE

```bash
pip install pyinstaller
pyinstaller WallMusic.spec --noconfirm
```

打包后的文件位于 `dist/` 目录。

## 配置

### 壁纸 API
默认使用 `https://www.loliapi.com/acg/`，可在设置中自定义。

### 音乐 API
默认使用 `https://api.suyanw.cn/api/wyrp.php`，支持以下分类：
- 榜单随机歌曲
- 新歌榜
- 飙升榜
- 原创榜

### 本地音乐库
- 数据库文件：`music.db`（SQLite）
- 支持添加、删除、搜索歌曲
- 加权随机播放（优先播放次数少的歌曲）

## 项目结构

```
WallMusic/
├── main.py                 # 程序入口
├── requirements.txt        # 依赖列表
├── core/                   # 核心模块
│   ├── api_client.py       # API 客户端
│   ├── config_manager.py   # 配置管理
│   ├── local_music_db.py   # 本地音乐数据库
│   ├── lyric_parser.py     # 歌词解析器
│   ├── music_manager.py    # 音乐管理器
│   └── wallpaper_manager.py# 壁纸管理器
├── ui/                     # UI 组件
│   ├── main_window.py      # 主窗口
│   ├── music_widget.py     # 音乐控件
│   ├── wallpaper_widget.py # 壁纸控件
│   ├── lyric_widget.py     # 歌词控件
│   ├── settings_dialog.py  # 设置对话框
│   ├── title_bar.py        # 标题栏
│   └── tray_icon.py        # 系统托盘
├── utils/                  # 工具模块
│   ├── constants.py        # 常量定义
│   ├── logger.py           # 日志工具
│   └── autostart.py        # 开机启动
└── resources/              # 资源文件
    ├── icons/              # 图标
    └── styles/             # 样式表
```

## 技术栈

- **GUI**: PyQt6
- **HTTP 客户端**: httpx
- **媒体播放**: QtMultimedia
- **数据库**: SQLite
- **打包工具**: PyInstaller

## 版本历史

### v1.6.4 (2025-02-17)
- 完整修复本地音乐库所有问题
- 增强歌词解析（过滤作词作曲等元数据）
- Alist 专用请求头解决 403 问题
- 切换本地库自动播放

### v1.6.3
- 本地歌词显示修复
- FFmpeg stderr 彻底抑制

### v1.6.2
- 日志噪音修复
- 歌词简繁体去重

### v1.6.1
- 歌词格式适配
- 403 问题修复

### v1.6.0
- 新增本地音乐数据库支持
- 双音乐源切换

## 许可证

MIT License

## 作者

lisylva-lee
