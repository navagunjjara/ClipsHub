import os
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from faster_whisper import WhisperModel

class AudioTranscriber:
    """Extracts audio and generates word-level & sentence-level timestamps using faster-whisper."""

    def __init__(self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8"):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    @property
    def model(self):
        if self._model is None:
            self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
        return self._model

    @staticmethod
    def extract_audio(video_path: str, output_wav: Optional[str] = None) -> str:
        """Extracts 16kHz mono WAV audio from video using FFmpeg."""
        if output_wav is None:
            output_wav = str(Path(video_path).with_suffix(".audio.wav"))

        if not os.path.exists(output_wav):
            cmd = [
                "ffmpeg", "-y", "-i", video_path,
                "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
                output_wav
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return output_wav

    def transcribe(self, video_path: str) -> Dict[str, Any]:
        """Transcribes the video audio, returning language and timestamped segments."""
        audio_path = self.extract_audio(video_path)
        segments_raw, info = self.model.transcribe(
            audio_path,
            beam_size=1,
            word_timestamps=True,
            vad_filter=True
        )

        segments = []
        full_text = []

        for seg in segments_raw:
            text = seg.text.strip()
            full_text.append(text)
            words = []
            if seg.words:
                for w in seg.words:
                    words.append({
                        "word": w.word.strip(),
                        "start": round(w.start, 2),
                        "end": round(w.end, 2),
                        "probability": round(w.probability, 2)
                    })

            segments.append({
                "start": round(seg.start, 2),
                "end": round(seg.end, 2),
                "text": text,
                "words": words
            })

        return {
            "audio_path": audio_path,
            "language": info.language,
            "language_probability": round(info.language_probability, 2),
            "full_text": " ".join(full_text),
            "segments": segments
        }
