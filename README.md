# 视频转文字工具

一个基于 Flask + Whisper 的视频转文字、Web字幕下载工具。

## 功能

- **仅下载音频** - 下载音频并使用 Whisper 转录为文字
- **仅下载字幕** - 下载 YouTube 视频的上传字幕
- **下载视频+原字幕** - 下载视频（含视频+音频），同时下载原字幕，并使用 Whisper 转录

## 环境要求

- Python 3.8+
- FFmpeg
- Node.js（用于下载字幕，需安装 yt-dlp 的 JS 运行时）

## 安装

1. 克隆项目：
```bash
git clone <你的仓库地址>
cd <项目目录>
```

2. 安装依赖：
```bash
pip install -r requirements.txt
```

3. 安装 FFmpeg（Windows）：

   - 下载 [FFmpeg](https://ffmpeg.org/download.html)
   - 将 `ffmpeg.exe` 所在路径添加到系统环境变量 PATH

4. 安装 Node.js（用于字幕下载）：
   - 下载 [Node.js](https://nodejs.org/)

## 使用方法

1. 启动服务：
```bash
python app.py
```

2. 打开浏览器访问：`http://127.0.0.1:5000`

3. 输入视频链接，选择下载模式，点击开始处理

## 下载模式说明

| 模式 | 说明 |
|------|------|
| 仅下载音频 | 只下载音频，使用 Whisper 转录为文字 |
| 仅下载字幕 | 只下载视频的上传字幕（不支持自动字幕） |
| 下载视频+原字幕 | 下载完整视频，提取音频转录，同时下载原字幕 |

## 依赖

- Flask
- flask-cors
- yt-dlp
- openai-whisper
- ffmpeg

## 注意事项

- 首次运行会自动下载 Whisper 模型（约140MB）
- 下载字幕需要 Node.js 环境
- 部分视频可能没有上传字幕，无法下载
- YouTube 可能限制下载频率，遇到 429 错误请稍后重试
