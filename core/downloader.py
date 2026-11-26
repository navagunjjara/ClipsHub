import os
import re
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional

class VideoDownloader:
    """Handles downloading videos from YouTube, Twitch, etc. using yt-dlp, or processing local files."""

    def __init__(self, download_dir: str = "downloads"):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def get_video_info(file_path: str) -> Dict[str, Any]:
        """Inspects video file metadata using ffprobe."""
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size,bit_rate:stream=width,height,r_frame_rate,codec_name",
            "-of", "json", file_path
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        data = json.loads(result.stdout)
        
        duration = float(data.get("format", {}).get("duration", 0))
        streams = data.get("streams", [])
        video_stream = next((s for s in streams if "width" in s and s["width"] is not None), {})
        
        width = int(video_stream.get("width", 1920))
        height = int(video_stream.get("height", 1080))
        fps_str = video_stream.get("r_frame_rate", "30/1")
        if "/" in fps_str:
            num, den = fps_str.split("/")
            fps = float(num) / float(den) if float(den) != 0 else 30.0
        else:
            fps = float(fps_str)

        return {
            "path": str(Path(file_path).resolve()),
            "duration": duration,
            "width": width,
            "height": height,
            "fps": fps
        }

    def process_source(self, source: str, quality: str = "1080p_premium") -> Dict[str, Any]:
        """Accepts either a URL or a local file path and ensures media is ready for processing."""
        local_path = Path(source)
        if local_path.is_file():
            info = self.get_video_info(str(local_path))
            info["title"] = local_path.stem
            return info

        import yt_dlp
        out_template = str(self.download_dir / "%(title).60s_%(id)s.%(ext)s")

        # Map quality preference to yt-dlp format string
        if quality in ["1080p_premium", "1080p", "auto"]:
            format_str = "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"
        elif quality == "720p":
            format_str = "bestvideo[height<=720]+bestaudio/best[height<=720]/best"
        elif quality == "480p":
            format_str = "bestvideo[height<=480]+bestaudio/best[height<=480]/best"
        elif quality == "360p":
            format_str = "bestvideo[height<=360]+bestaudio/best[height<=360]/best"
        else:
            format_str = "bestvideo+bestaudio/best"

        # Find node if available for yt-dlp JS runtime
        import shutil
        node_path = shutil.which("node") or "/home/wadmin/.nvm/versions/node/v25.8.1/bin/node"

        ydl_opts = {
            "format": format_str,
            "outtmpl": out_template,
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
        }
        if node_path and os.path.exists(node_path):
            ydl_opts["js_runtimes"] = {"node": {"path": node_path}}

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            meta = ydl.extract_info(source, download=True)
            filename = ydl.prepare_filename(meta)
            # Ensure mp4 extension if merged
            if not os.path.exists(filename):
                mp4_filename = os.path.splitext(filename)[0] + ".mp4"
                if os.path.exists(mp4_filename):
                    filename = mp4_filename

        info = self.get_video_info(filename)
        info["title"] = meta.get("title", Path(filename).stem)
        info["uploader"] = meta.get("uploader", "Unknown")
        return info
