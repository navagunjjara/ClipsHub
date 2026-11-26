import os
import subprocess
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional

class VideoReframer:
    """High-quality 9:16 vertical video renderer with lanczos scaling and visually lossless H.264 encoding."""

    def __init__(self, output_dir: str = "output_clips"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def get_dimensions(video_path: str):
        cap = cv2.VideoCapture(video_path)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1920)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080)
        cap.release()
        return w, h

    @staticmethod
    def detect_face_centers(video_path: str, start_time: float, duration: float, sample_fps: float = 3.0) -> float:
        """Samples frames across the clip to find median face center."""
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return 0.5

        orig_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        width = cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1920
        height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080

        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        cascade = cv2.CascadeClassifier(cascade_path)

        cap.set(cv2.CAP_PROP_POS_MSEC, start_time * 1000.0)
        step_frames = max(1, int(orig_fps / sample_fps))
        max_frames = int(duration * orig_fps)

        centers_x = []
        frame_idx = 0

        while frame_idx < max_frames:
            ret, frame = cap.read()
            if not ret: break

            if frame_idx % step_frames == 0:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                small = cv2.resize(gray, (640, int(640 * height / width)))
                faces = cascade.detectMultiScale(small, scaleFactor=1.15, minNeighbors=4, minSize=(30, 30))
                for (x, y, w, h) in faces:
                    center_frac = (x + w / 2.0) / 640.0
                    centers_x.append(center_frac)

            frame_idx += 1

        cap.release()
        if centers_x:
            return float(np.median(centers_x))
        return 0.5

    # Quality configurations matching YouTube-style settings
    QUALITY_PROFILES = {
        "1080p_premium": {"width": 1080, "height": 1920, "crf": 16, "abitrate": "256k", "preset": "medium"},
        "1080p":         {"width": 1080, "height": 1920, "crf": 18, "abitrate": "192k", "preset": "medium"},
        "720p":          {"width": 720,  "height": 1280, "crf": 20, "abitrate": "128k", "preset": "fast"},
        "480p":          {"width": 480,  "height": 854,  "crf": 22, "abitrate": "96k",  "preset": "veryfast"},
        "360p":          {"width": 360,  "height": 640,  "crf": 24, "abitrate": "64k",  "preset": "veryfast"},
    }

    def render_clip(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        output_name: str,
        mode: str = "cinema_canvas",
        quality: str = "1080p_premium",
        ass_subtitles_path: Optional[str] = None
    ) -> str:
        """
        Renders a vertical 9:16 short matching the chosen quality profile (1080p Premium, 1080p, 720p, 480p, 360p).
        """
        profile = self.QUALITY_PROFILES.get(quality, self.QUALITY_PROFILES["1080p_premium"])
        out_w = profile["width"]
        out_h = profile["height"]
        crf = profile["crf"]
        abitrate = profile["abitrate"]
        preset = profile["preset"]

        duration = end_time - start_time
        output_file = str(self.output_dir / output_name)
        in_w, in_h = self.get_dimensions(video_path)
        is_already_vertical = in_h >= in_w

        is_complex = False

        if is_already_vertical:
            vf = f"scale={out_w}:{out_h}:flags=lanczos:force_original_aspect_ratio=decrease,pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2"
            if ass_subtitles_path and os.path.exists(ass_subtitles_path):
                escaped_ass = ass_subtitles_path.replace(":", "\\:").replace("'", "\\'")
                vf += f",ass='{escaped_ass}'"
        else:
            if mode == "cinema_canvas":
                # Cinema Canvas: main video fills ~65% of vertical space, centered
                # over a blurred full-frame background for a cinematic look.
                fg_target_h = int(out_h * 0.65)  # ~1248 for 1920h
                # Scale foreground: fit within out_w x fg_target_h keeping aspect ratio
                # For 16:9 source into 1080-wide box: height = 1080*9/16 = 607 (too small)
                # So we scale to height=fg_target_h and let width auto-calculate
                in_ar = in_w / in_h if in_h > 0 else 16/9
                fg_w_if_height_limited = int(fg_target_h * in_ar)
                if fg_w_if_height_limited <= out_w:
                    # Height-limited: scale to target height, width fits within out_w
                    fg_scale = f"scale=-2:{fg_target_h}:flags=lanczos"
                else:
                    # Width-limited: scale to out_w, height auto (but cap at fg_target_h)
                    fg_scale = f"scale={out_w}:-2:flags=lanczos"
                vf = (
                    f"[0:v]scale={out_w}:{out_h}:flags=lanczos:force_original_aspect_ratio=increase,crop={out_w}:{out_h},boxblur=25:5[bg];"
                    f"[0:v]{fg_scale}[fg];"
                    f"[bg][fg]overlay=(W-w)/2:(H-h)/2"
                )
                if ass_subtitles_path and os.path.exists(ass_subtitles_path):
                    escaped_ass = ass_subtitles_path.replace(":", "\\:").replace("'", "\\'")
                    vf += f"[v];[v]ass='{escaped_ass}'"
                is_complex = True
            elif mode == "blur_canvas":
                # Blur Canvas: similar but foreground is smaller, more background visible
                fg_target_h = int(out_h * 0.50)  # ~960 for 1920h
                in_ar = in_w / in_h if in_h > 0 else 16/9
                fg_w_if_height_limited = int(fg_target_h * in_ar)
                if fg_w_if_height_limited <= out_w:
                    fg_scale = f"scale=-2:{fg_target_h}:flags=lanczos"
                else:
                    fg_scale = f"scale={out_w}:-2:flags=lanczos"
                vf = (
                    f"[0:v]scale={out_w}:{out_h}:flags=lanczos:force_original_aspect_ratio=increase,crop={out_w}:{out_h},boxblur=25:5[bg];"
                    f"[0:v]{fg_scale}[fg];"
                    f"[bg][fg]overlay=(W-w)/2:(H-h)/2"
                )
                if ass_subtitles_path and os.path.exists(ass_subtitles_path):
                    escaped_ass = ass_subtitles_path.replace(":", "\\:").replace("'", "\\'")
                    vf += f"[v];[v]ass='{escaped_ass}'"
                is_complex = True
            elif mode == "split_screen":
                half_h = out_h // 2
                center_x = self.detect_face_centers(video_path, start_time, duration)
                vf = (
                    f"[0:v]crop=ih:ih:min(max(0\\,iw*{center_x:.3f}-ih/2)\\,iw-ih):0,scale={out_w}:{half_h}:flags=lanczos[top];"
                    f"[0:v]scale={out_w}:{half_h}:flags=lanczos:force_original_aspect_ratio=decrease,pad={out_w}:{half_h}:(ow-iw)/2:(oh-ih)/2:black[bot];"
                    f"[top][bot]vstack=inputs=2"
                )
                if ass_subtitles_path and os.path.exists(ass_subtitles_path):
                    escaped_ass = ass_subtitles_path.replace(":", "\\:").replace("'", "\\'")
                    vf += f"[v];[v]ass='{escaped_ass}'"
                is_complex = True
            elif mode == "smart_crop":
                center_x_frac = self.detect_face_centers(video_path, start_time, duration)
                vf = (
                    f"crop=ih*9/16:ih:min(max(0\\,iw*{center_x_frac:.3f}-(ih*9/16)/2)\\,iw-(ih*9/16)):0,"
                    f"scale={out_w}:{out_h}:flags=lanczos"
                )
                if ass_subtitles_path and os.path.exists(ass_subtitles_path):
                    escaped_ass = ass_subtitles_path.replace(":", "\\:").replace("'", "\\'")
                    vf += f",ass='{escaped_ass}'"
            else:  # center_crop
                vf = f"crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale={out_w}:{out_h}:flags=lanczos"
                if ass_subtitles_path and os.path.exists(ass_subtitles_path):
                    escaped_ass = ass_subtitles_path.replace(":", "\\:").replace("'", "\\'")
                    vf += f",ass='{escaped_ass}'"

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_time:.2f}",
            "-t", f"{duration:.2f}",
            "-i", video_path,
            "-filter_complex" if is_complex else "-vf", vf,
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-c:a", "aac",
            "-b:a", abitrate,
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            output_file
        ]

        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return output_file
