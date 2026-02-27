# WallMusic 部署文档

## 项目概述

WallMusic 是一款桌面壁纸和音乐播放器应用，基于 PyQt6 开发，具有以下功能：

- **壁纸功能**：定时自动更换桌面壁纸，支持自定义API源
- **音乐功能**：在线随机播放音乐，支持多种榜单分类
- **系统托盘**：最小化到托盘，后台运行
- **暗色主题**：Catppuccin Mocha 风格界面
- **开机启动**：支持设置开机自动启动
- **自动播放**：启动时自动播放音乐

## 系统要求

- **操作系统**：Windows 10/11
- **Python**：3.9+（开发环境）
- **网络**：需要互联网连接（访问API）

## 快速开始

### 方式一：直接运行 EXE

1. 从 `dist/` 目录获取 `WallMusic.exe`
2. 双击运行即可

### 方式二：源码运行

```powershell
# 1. 进入项目目录
cd E:\trae_cn项目\WallMusic

# 2. 安装依赖
pip install -r requirements.txt

# 3. 运行
python main.py
```

## 项目结构

```
WallMusic/
├── main.py                 # 程序入口
├── requirements.txt        # 依赖清单
├── config.json            # 配置文件
├── WallMusic.spec         # PyInstaller 打包配置
├── DEPLOY.md              # 部署文档
├── resources/
│   └── styles/
│       └── dark_theme.qss # 暗色主题样式
├── core/
│   ├── config_manager.py  # 配置管理
│   ├── api_client.py      # API客户端
│   ├── wallpaper_manager.py # 壁纸管理
│   └── music_manager.py   # 音乐管理
├── ui/
│   ├── main_window.py     # 主窗口
│   ├── title_bar.py       # 标题栏
│   ├── wallpaper_widget.py # 壁纸面板
│   ├── music_widget.py    # 音乐面板
│   ├── settings_dialog.py # 设置对话框
│   └── tray_icon.py       # 系统托盘
├── utils/
│   ├── constants.py       # 常量定义
│   ├── logger.py          # 日志模块
│   └── autostart.py       # 开机启动模块
├── wallpapers/            # 壁纸存储目录
├── logs/                  # 日志目录
└── dist/
    └── WallMusic.exe      # 打包后的可执行文件
```

## 配置说明

配置文件 `config.json`：

```json
{
    "wallpaper": {
        "api_url": "https://www.loliapi.com/acg/",
        "interval_minutes": 30,
        "enabled": true,
        "auto_change": true,
        "save_path": "./wallpapers/"
    },
    "music": {
        "api_url": "https://api.suyanw.cn/api/wyrp.php",
        "volume": 70,
        "category": "榜单随机歌曲",
        "auto_play": false
    },
    "app": {
        "minimize_to_tray": true,
        "start_minimized": false,
        "auto_start": false,
        "theme": "dark"
    }
}
```

### 配置项说明

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| wallpaper.api_url | 壁纸API地址 | https://www.loliapi.com/acg/ |
| wallpaper.interval_minutes | 更换间隔（分钟） | 30 |
| wallpaper.auto_change | 是否自动更换壁纸 | true |
| wallpaper.save_path | 壁纸保存路径 | ./wallpapers/ |
| music.api_url | 音乐API地址 | https://api.suyanw.cn/api/wyrp.php |
| music.volume | 音量（0-100） | 70 |
| music.category | 歌曲分类 | 榜单随机歌曲 |
| music.auto_play | 启动时自动播放 | false |
| app.minimize_to_tray | 关闭时最小化到托盘 | true |
| app.auto_start | 开机自动启动 | false |

### 音乐分类选项

- 榜单随机歌曲
- 新歌榜
- 飙升榜
- 原创榜

## 打包发布

### 打包命令

```powershell
pyinstaller --onefile --windowed --name WallMusic `
    --add-data "resources/styles/dark_theme.qss;resources/styles" `
    --add-data "config.json;." `
    main.py
```

### 打包参数说明

- `--onefile`：打包为单个可执行文件
- `--windowed`：无控制台窗口
- `--name`：输出文件名
- `--add-data`：添加资源文件

### 输出位置

打包后的文件位于 `dist/WallMusic.exe`

## 使用说明

### 主界面操作

1. **壁纸面板**
   - 查看当前壁纸预览
   - 设置更换间隔
   - 点击"换一张"手动更换壁纸
   - 查看下次更换倒计时
   - 状态徽章显示"自动/手动"模式

2. **音乐面板**
   - 显示歌曲封面、名称、歌手
   - 播放/暂停按钮
   - 下一首按钮
   - 进度条拖动
   - 音量调节

3. **系统托盘**
   - 双击托盘图标显示主窗口
   - 右键菜单快捷操作

### 设置对话框

通过标题栏设置按钮或托盘菜单进入设置：

**通用设置**
- 自动更换壁纸开关
- 启动时自动播放开关
- 开机自动启动开关

**壁纸设置**
- 修改壁纸API地址
- 设置更换间隔

**音乐设置**
- 修改音乐API地址
- 选择歌曲分类

## 日志

日志文件存储在 `logs/` 目录，按日期命名：
- 格式：`YYYYMMDD.log`
- 包含调试信息和错误记录

## 常见问题

### Q: 壁纸无法更换？
A: 检查网络连接，确保能访问壁纸API

### Q: 音乐无法播放？
A: 可能是会员歌曲被跳过，程序会自动重试获取其他歌曲

### Q: 托盘图标不显示？
A: 检查Windows系统托盘设置，确保允许显示托盘图标

### Q: 开机启动不生效？
A: 以管理员权限运行程序，或手动检查注册表项

## 技术栈

- **GUI框架**：PyQt6 6.10.2
- **HTTP客户端**：httpx 0.28.1
- **图像处理**：Pillow 12.1.1
- **打包工具**：PyInstaller 6.18.0

## 版本信息

- **版本**：1.2.0
- **发布日期**：2026-02-13

## 更新日志

### v1.2.0 (2026-02-13)
- 全新现代化UI设计
- 新增自动更换壁纸开关
- 新增启动时自动播放功能
- 新增开机自动启动功能
- 圆角封面组件
- macOS风格窗口按钮
- 卡片式布局
- 状态徽章显示

### v1.0.0 (2026-02-13)
- 初始版本发布
- 壁纸自动更换功能
- 音乐播放功能
- 系统托盘支持

## 许可证

本项目仅供学习和个人使用。
