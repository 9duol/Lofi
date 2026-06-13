# 16kbps Lofi 音频压缩器

一个使用 PyQt6 构建的现代 GUI 音频处理工具，用于将音频转换为带有 Lofi 效果的 16kbps MP3 文件。

## 功能特点

- 🎵 支持多种音频格式输入（MP3、WAV、FLAC、OGG、M4A）
- 🎛️ 可调节的低通滤波器（1000-8000 Hz）
- 🔊 位深度降低效果（4-12 位）
- 💾 自动压缩到 16kbps 比特率
- 🖥️ 现代化的 PyQt6 用户界面

## 安装依赖

首先需要安装 FFmpeg（pydub 依赖）：

### Windows
从 https://ffmpeg.org/download.html 下载并添加到系统 PATH 中，或使用以下方法：

```bash
# 使用 Chocolatey
choco install ffmpeg

# 或使用 Scoop
scoop install ffmpeg
```

### macOS
```bash
brew install ffmpeg
```

### Linux (Ubuntu/Debian)
```bash
sudo apt-get install ffmpeg
```

然后安装 Python 依赖：

```bash
pip install -r requirements.txt
```

## 使用方法

1. 运行程序：
```bash
python lofi_compressor.py
```

2. 点击「选择音频文件」按钮选择要处理的音频

3. 调整 Lofi 效果参数：
   - 低通滤波截止频率：控制高频衰减
   - 位深度降低：增加复古/低保真效果

4. 点击「处理并压缩」，选择保存位置

5. 等待处理完成！

## 技术栈

- **PyQt6**: 现代 GUI 框架
- **pydub**: 音频处理库
- **numpy/scipy**: 数字信号处理
- **FFmpeg**: 音频编解码后端
