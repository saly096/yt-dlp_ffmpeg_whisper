# -*- coding: utf-8 -*-
from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import subprocess
import json
import os
import uuid
import glob
import whisper

app = Flask(__name__)
CORS(app)

TEMP_DIR = "temp_outputs"

if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/process', methods=['POST'])
def process_video():
    data = request.json
    url = data.get('url', '').strip()
    download_mode = data.get('downloadMode', 'audio')

    if not url:
        return jsonify({'success': False, 'error': '请输入视频链接'})

    task_id = str(uuid.uuid4())
    output_dir = os.path.join(TEMP_DIR, task_id)
    os.makedirs(output_dir, exist_ok=True)

    try:
        # 根据下载模式处理
        if download_mode == 'audio':
            # 仅下载音频
            cmd = f'yt-dlp -x --audio-format m4a -o "{output_dir}/%(title)s_%(id)s.%(ext)s" "{url}"'
            subprocess.run(cmd, shell=True, check=True)
            
            audio_files = glob.glob(os.path.join(output_dir, "*.m4a")) + \
                         glob.glob(os.path.join(output_dir, "*.mp3")) + \
                         glob.glob(os.path.join(output_dir, "*.wav"))
            if not audio_files:
                return jsonify({'success': False, 'error': '音频下载失败'})
            audio_file = audio_files[0]
            video_file = None
            download_subtitle = False
        elif download_mode == 'video':
            # 仅下载字幕
            cmd = f'yt-dlp --skip-download --write-subs --write-auto-subs --all-subs --js-runtimes node --remote-components ejs:github -o "{output_dir}/%(title)s_%(id)s" "{url}"'
            subprocess.run(cmd, shell=True)
            
            subtitle_files = glob.glob(os.path.join(output_dir, "*.vtt")) + \
                           glob.glob(os.path.join(output_dir, "*.srt")) + \
                           glob.glob(os.path.join(output_dir, "*.ass")) + \
                           glob.glob(os.path.join(output_dir, "*.ssa"))
            subtitle_files = [f for f in subtitle_files if "_text" not in f and "_subtitle" not in f and "_words" not in f]
            
            if not subtitle_files:
                return jsonify({'success': False, 'error': '未找到字幕文件，该视频可能没有字幕'})
            
            return jsonify({
                'success': True,
                'task_id': task_id,
                'files': {'original_sub': [os.path.basename(f) for f in subtitle_files]},
                'text': '字幕下载完成'
            })
        elif download_mode == 'video_subtitle':
            # 下载视频+字幕
            cmd = f'yt-dlp -f "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" --write-subs --write-auto-subs --sub-lang zh-Hans,zh-CN,en --js-runtimes node --remote-components ejs:github -o "{output_dir}/%(title)s_%(id)s.%(ext)s" "{url}"'
            subprocess.run(cmd, shell=True, check=True)
            
            video_files = glob.glob(os.path.join(output_dir, "*.mp4")) + \
                          glob.glob(os.path.join(output_dir, "*.mkv")) + \
                          glob.glob(os.path.join(output_dir, "*.webm"))
            if not video_files:
                return jsonify({'success': False, 'error': '下载失败'})
            video_file = video_files[0]
            download_subtitle = True
        else:
            # 下载视频（不含字幕）
            cmd = f'yt-dlp -f "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" -o "{output_dir}/%(title)s_%(id)s.%(ext)s" "{url}"'
            subprocess.run(cmd, shell=True, check=True)
            
            video_files = glob.glob(os.path.join(output_dir, "*.mp4")) + \
                          glob.glob(os.path.join(output_dir, "*.mkv")) + \
                          glob.glob(os.path.join(output_dir, "*.webm"))
            if not video_files:
                return jsonify({'success': False, 'error': '下载失败'})
            video_file = video_files[0]
            download_subtitle = False

        # 如果是视频模式，提取音频
        if video_file:
            audio_file = video_file + ".m4a"
            cmd = f'ffmpeg -y -i "{video_file}" -vn -acodec copy "{audio_file}"'
            result = subprocess.run(cmd, shell=True, capture_output=True)
            
            if result.returncode != 0:
                cmd = f'ffmpeg -y -i "{video_file}" -vn -acodec libmp3lame -q:a 2 "{audio_file}"'
                subprocess.run(cmd, shell=True)

        if not os.path.exists(audio_file):
            return jsonify({'success': False, 'error': '音频提取失败'})

        # 查找原视频字幕
        subtitle_files = []
        if download_subtitle and video_file:
            subtitle_files = glob.glob(os.path.join(output_dir, "*.vtt")) + \
                           glob.glob(os.path.join(output_dir, "*.srt")) + \
                           glob.glob(os.path.join(output_dir, "*.ass")) + \
                           glob.glob(os.path.join(output_dir, "*.ssa"))
            subtitle_files = [f for f in subtitle_files if "_text" not in f and "_subtitle" not in f and "_words" not in f]

        # Whisper转录
        model = whisper.load_model("base")
        result = model.transcribe(audio_file, language="zh")

        base_name = audio_file
        output_files = {}

        # 保存纯文本
        text_file = base_name + "_text.txt"
        with open(text_file, "w", encoding="utf-8") as f:
            f.write(result["text"])
        output_files['text'] = os.path.basename(text_file)

        # 保存SRT字幕
        def seconds_to_srt_time(seconds):
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            millis = int((seconds - int(seconds)) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

        srt_file = base_name + "_subtitle.srt"
        with open(srt_file, "w", encoding="utf-8") as f:
            for i, segment in enumerate(result["segments"], 1):
                f.write(f"{i}\n")
                f.write(f"{seconds_to_srt_time(segment['start'])} --> {seconds_to_srt_time(segment['end'])}\n")
                f.write(f"{segment['text'].strip()}\n\n")
        output_files['srt'] = os.path.basename(srt_file)

        # 保存JSON
        json_data = {
            "text": result["text"],
            "segments": [
                {"start": round(seg["start"], 3), "end": round(seg["end"], 3), "text": seg["text"].strip()}
                for seg in result["segments"]
            ]
        }
        json_file = base_name + "_words.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
        output_files['json'] = os.path.basename(json_file)

        # 添加原视频字幕
        if subtitle_files:
            output_files['original_sub'] = [os.path.basename(f) for f in subtitle_files]

        # 清理
        os.remove(audio_file)
        if video_file and os.path.exists(video_file):
            os.remove(video_file)

        return jsonify({
            'success': True,
            'task_id': task_id,
            'files': output_files,
            'text': result["text"][:200] + "..." if len(result["text"]) > 200 else result["text"]
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/download/<task_id>/<file_type>')
def download_file(task_id, file_type):
    file_map = {'text': '*_text.txt', 'srt': '*_subtitle.srt', 'json': '*_words.json'}
    pattern = file_map.get(file_type)
    if not pattern:
        return "Not found", 404
    
    search_dir = os.path.join(TEMP_DIR, task_id)
    files = glob.glob(os.path.join(search_dir, pattern))
    if files:
        return send_file(files[0], as_attachment=True)
    return "Not found", 404

@app.route('/api/download_original/<task_id>/<filename>')
def download_original_subtitle(task_id, filename):
    search_dir = os.path.join(TEMP_DIR, task_id)
    files = glob.glob(os.path.join(search_dir, filename))
    if files:
        return send_file(files[0], as_attachment=True)
    return "Not found", 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
