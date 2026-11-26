import math
from pathlib import Path
from typing import List, Dict, Any

class SubtitleGenerator:
    """Generates viral, high-engagement ASS subtitle files with bold styling and punchy word phrasing."""

    @staticmethod
    def format_timestamp_ass(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int(round((seconds - int(seconds)) * 100))
        if cs >= 100: cs = 99
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    def generate_ass(
        self,
        segments: List[Dict[str, Any]],
        clip_start: float,
        clip_end: float,
        output_path: str,
        highlight_color: str = "&H0000FFFF"  # Yellow
    ):
        """
        Creates TikTok / Reels / Shorts style bold captions.
        Words are grouped in 2-4 word punchy bursts with heavy outline and drop shadow for maximum readability.
        """
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ViralBold,DejaVu Sans,72,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,2,50,50,460,1
Style: ViralYellow,DejaVu Sans,72,{highlight_color},&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,2,50,50,460,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        events = []
        for seg in segments:
            seg_start = seg["start"]
            seg_end = seg["end"]

            if seg_end <= clip_start or seg_start >= clip_end:
                continue

            words = seg.get("words", [])
            if words:
                # Group words into 3-word punchy chunks for rapid visual engagement
                chunk_size = 3
                for i in range(0, len(words), chunk_size):
                    chunk = words[i:i + chunk_size]
                    w_start = max(0.0, chunk[0]["start"] - clip_start)
                    w_end = min(clip_end - clip_start, chunk[-1]["end"] - clip_start)
                    if w_end <= w_start:
                        continue

                    # Highlight the key word in yellow, rest in white
                    raw_words = [w["word"].upper() for w in chunk]
                    if len(raw_words) > 1:
                        # Emphasize first or middle word with yellow highlight
                        text = f"{{\\c{highlight_color}}}{raw_words[0]}{{\\r}} " + " ".join(raw_words[1:])
                    else:
                        text = f"{{\\c{highlight_color}}}{raw_words[0]}{{\\r}}"

                    events.append(f"Dialogue: 0,{self.format_timestamp_ass(w_start)},{self.format_timestamp_ass(w_end)},ViralBold,,0,0,0,,{text}")
            else:
                rel_start = max(0.0, seg_start - clip_start)
                rel_end = min(clip_end - clip_start, seg_end - clip_start)
                if rel_end > rel_start:
                    text = f"{{\\c{highlight_color}}}{seg['text'].upper()}{{\\r}}"
                    events.append(f"Dialogue: 0,{self.format_timestamp_ass(rel_start)},{self.format_timestamp_ass(rel_end)},ViralBold,,0,0,0,,{text}")

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(header)
            f.write("\n".join(events))
            f.write("\n")
        return output_path
