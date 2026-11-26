# 🎬 AI Video Clipper & Reframer

An end-to-end automated pipeline that ingests long-form videos (YouTube, Twitch, or local MP4/MKV files), transcribes audio with **faster-whisper**, detects the most viral and engaging highlight segments, burns styled animated captions, reframes them into **9:16 vertical shorts (1080×1920)**, and saves them locally into your output folder.

---

## 🚀 Key Features

* **Universal Ingestion**: Accepts YouTube URLs, Twitch URLs, or local media files via `yt-dlp`.
* **Ultra-Fast Transcription**: Uses `faster-whisper` running with `int8` quantization on CPU across all 12 threads.
* **Intelligent Highlight Detection**: Identifies viral moments based on speech rate, hook keywords, questions, and sentence completeness (ensuring clips don't cut off mid-sentence).
* **YouTube-Style Quality Selector**:
  * `1080p_premium` *(Enhanced Bitrate - visually lossless, 256k audio)*
  * `1080p` *(Standard High Definition)*
  * `720p` *(Fast HD rendering)*
  * `480p` / `360p` *(Fast lightweight previews)*
* **Visual Reframing Modes**:
  1. `cinema_canvas` *(Recommended HQ)*: 16:9 foreground enlarged to fill 65% of screen height over ambient blurred canvas.
  2. `split_screen`: Stacked dual layout (top: zoomed 1:1 on speaker, bottom: full scene).
  3. `smart_crop`: Full-bleed 9:16 vertical crop with face tracking.
  4. `blur_canvas`: Standard 16:9 centered with blurred background.
  5. `center_crop`: Direct 9:16 center crop.
* **Styled Captions**: Automatically generates and burns centered, bold, yellow/white captions with dark outline into each vertical short.
* **Local Folder Storage**: Generated clips and summary JSON metadata are saved cleanly to `output_clips/<video_name>/`.
* **Two Interfaces**:
  * **Interactive CLI / Non-interactive CLI** (`./run.sh` or `python clip.py`)
  * **Web Dashboard** (`./run.sh --web` or `python web_app.py`)

---

## 🛠️ Quick Start

### 1. Using the Interactive CLI Wizard
Simply run:
```bash
./run.sh
```
It will guide you with prompts to enter your URL, choose the number of clips, select reframing mode, and toggle captions.

### 2. Using Non-Interactive CLI
```bash
# Clip from a YouTube URL
./run.sh --url "https://www.youtube.com/watch?v=EXAMPLE_ID" --clips 3 --mode blur_canvas

# Clip from a local video file
./run.sh --input "/path/to/my_video.mp4" --clips 2 --mode smart_crop
```

#### CLI Options:
* `--url`, `-u`: YouTube / Twitch video URL
* `--input`, `-i`: Local video file path
* `--clips`, `-c`: Number of clips to extract (default: `3`)
* `--mode`, `-m`: Reframing style (`blur_canvas`, `smart_crop`, `center_crop`)
* `--min-len`: Minimum clip length in seconds (default: `15`)
* `--max-len`: Maximum clip length in seconds (default: `60`)
* `--no-captions`: Skip burning styled subtitles
* `--output-dir`, `-o`: Custom output folder (default: `output_clips`)

---

### 3. Using the Web Dashboard
Launch the web interface:
```bash
./run.sh --web
```
Then open **`http://localhost:8000`** in your browser. You can paste a link, tune sliders, click **Generate**, watch the live progress bar, and preview / download the generated vertical clips directly.

---

## 📁 Output Folder Structure

Every processed video creates its own organized directory inside `output_clips/`:

```
output_clips/
└── <video_title_slug>/
    ├── clip_01_hook_title.mp4      <- Ready-to-post 1080x1920 vertical short
    ├── clip_02_hook_title.mp4
    ├── clip_03_hook_title.mp4
    ├── full_transcript.json        <- Complete word-level timestamped transcript
    └── clips_summary.json          <- Metadata, virality scores, and clip timestamps
```
