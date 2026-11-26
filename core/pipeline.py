import os
import re
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

from core.downloader import VideoDownloader
from core.transcriber import AudioTranscriber
from core.detector import HighlightDetector
from core.subtitles import SubtitleGenerator
from core.reframer import VideoReframer

class VideoClippingPipeline:
    """End-to-end automated pipeline to download, analyze, detect viral clips, and reframe to 9:16 vertical shorts."""

    def __init__(
        self,
        output_dir: str = "output_clips",
        downloads_dir: str = "downloads",
        whisper_model: str = "base",
        min_duration: float = 15.0,
        max_duration: float = 60.0,
        reframing_mode: str = "cinema_canvas",
        quality: str = "1080p_premium",
        burn_captions: bool = True
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.downloads_dir = Path(downloads_dir)
        self.downloads_dir.mkdir(parents=True, exist_ok=True)

        self.downloader = VideoDownloader(str(self.downloads_dir))
        self.transcriber = AudioTranscriber(model_size=whisper_model)
        self.detector = HighlightDetector(min_duration=min_duration, max_duration=max_duration)
        self.subtitles = SubtitleGenerator()
        self.reframer = VideoReframer(str(self.output_dir))

        self.reframing_mode = reframing_mode
        self.quality = quality
        self.burn_captions = burn_captions

    @staticmethod
    def slugify(text: str) -> str:
        """Converts string into safe filename slug."""
        text = text.lower()
        text = re.sub(r'[^a-z0-9]+', '_', text)
        return text.strip('_')[:40]

    def process(
        self,
        source: str,
        num_clips: int = 3,
        progress_callback: Optional[Callable[[str, float], None]] = None
    ) -> Dict[str, Any]:
        """
        Executes the full automated workflow:
        1. Ingestion / Download
        2. Audio Extraction & Transcription
        3. Highlight Detection
        4. Subtitle Generation & Reframing
        5. Saving outputs to folder
        """
        def update_progress(msg: str, percent: float):
            if progress_callback:
                progress_callback(msg, percent)

        # 1. Download / Ingest source
        update_progress("Downloading / Ingesting video...", 10)
        source_info = self.downloader.process_source(source, quality=self.quality)
        video_path = source_info["path"]
        video_title = source_info.get("title", "video")
        video_slug = self.slugify(video_title)

        # Create video-specific output subdirectory
        video_out_dir = self.output_dir / video_slug
        video_out_dir.mkdir(parents=True, exist_ok=True)
        self.reframer.output_dir = video_out_dir

        # 2. Transcribe
        update_progress("Transcribing audio with faster-whisper...", 30)
        transcript_data = self.transcriber.transcribe(video_path)

        # Save transcript to output folder
        transcript_path = video_out_dir / "full_transcript.json"
        with open(transcript_path, "w", encoding="utf-8") as f:
            json.dump(transcript_data, f, indent=2, ensure_ascii=False)

        # 3. Detect Highlights
        update_progress("Analyzing speech & detecting viral highlights...", 55)
        clips_metadata = self.detector.find_best_clips(transcript_data, max_clips=num_clips)

        # Fallback if no clips found (e.g. video shorter than min_duration)
        if not clips_metadata:
            total_duration = source_info["duration"]
            clips_metadata = [{
                "start": 0.0,
                "end": min(total_duration, 59.0),
                "duration": min(total_duration, 59.0),
                "score": 50.0,
                "title": video_title[:50],
                "text": transcript_data.get("full_text", "")[:100]
            }]

        # 4. Generate Subtitles and Render Clips
        rendered_clips = []
        total_clips = len(clips_metadata)

        for idx, clip in enumerate(clips_metadata, start=1):
            progress_val = 60 + int((idx / total_clips) * 35)
            update_progress(f"Rendering Clip {idx}/{total_clips}: {clip['title']}...", progress_val)

            clip_slug = self.slugify(clip["title"]) or f"clip_{idx:02d}"
            output_filename = f"clip_{idx:02d}_{clip_slug}.mp4"

            # Subtitles
            ass_path = None
            if self.burn_captions:
                ass_file = str(video_out_dir / f"clip_{idx:02d}.ass")
                self.subtitles.generate_ass(
                    segments=transcript_data["segments"],
                    clip_start=clip["start"],
                    clip_end=clip["end"],
                    output_path=ass_file
                )
                ass_path = ass_file

            # Render
            rendered_path = self.reframer.render_clip(
                video_path=video_path,
                start_time=clip["start"],
                end_time=clip["end"],
                output_name=output_filename,
                mode=self.reframing_mode,
                quality=self.quality,
                ass_subtitles_path=ass_path
            )

            clip_record = {
                "clip_number": idx,
                "title": clip["title"],
                "file_path": str(Path(rendered_path).resolve()),
                "file_name": output_filename,
                "start_time": clip["start"],
                "end_time": clip["end"],
                "duration": clip["duration"],
                "score": clip["score"],
                "transcript": clip["text"]
            }
            rendered_clips.append(clip_record)

        # Save metadata summary
        summary_path = video_out_dir / "clips_summary.json"
        summary_data = {
            "source": source,
            "title": video_title,
            "original_duration": source_info["duration"],
            "language": transcript_data.get("language"),
            "reframing_mode": self.reframing_mode,
            "captions_burned": self.burn_captions,
            "clips": rendered_clips
        }
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary_data, f, indent=2, ensure_ascii=False)

        update_progress("All clips generated successfully!", 100)
        return {
            "status": "success",
            "video_title": video_title,
            "output_directory": str(video_out_dir.resolve()),
            "clips": rendered_clips,
            "summary_file": str(summary_path.resolve())
        }
