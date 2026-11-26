import re
import math
from typing import List, Dict, Any

class HighlightDetector:
    """Detects high-engagement/viral segments based on speech density, sentence boundaries, and emotional triggers."""

    # Keywords that often indicate hooks, secrets, key takeaways, and emotional highs
    VIRAL_KEYWORDS = {
        "secret", "truth", "mistake", "never", "always", "how to", "why", "shocking",
        "crazy", "insane", "million", "money", "rule", "stop", "best", "worst",
        "hacks", "hack", "trick", "ai", "free", "revenue", "grow", "fast", "easy",
        "tips", "tip", "reason", "don't", "must", "warning", "important", "actually",
        "amazing", "incredible", "simple", "step", "first", "finally"
    }

    def __init__(self, min_duration: float = 20.0, max_duration: float = 60.0):
        self.min_duration = min_duration
        self.max_duration = max_duration

    def calculate_segment_score(self, text: str, duration: float, word_count: int) -> float:
        """Calculates engagement score based on speech pace, hook keywords, and question marks."""
        if duration <= 0:
            return 0.0

        # Speech density: ideal speaking rate is between 2.2 and 3.5 words per second
        words_per_sec = word_count / duration
        pace_score = math.exp(-0.5 * ((words_per_sec - 2.8) / 0.8) ** 2) * 40.0

        # Keyword density score
        lower_text = text.lower()
        matched_keywords = sum(1 for kw in self.VIRAL_KEYWORDS if re.search(r'\b' + re.escape(kw) + r'\b', lower_text))
        keyword_score = min(35.0, matched_keywords * 8.0)

        # Hook / question / exclamation score
        punctuation_score = 0.0
        if "?" in text:
            punctuation_score += 15.0
        if "!" in text:
            punctuation_score += 10.0

        total_score = pace_score + keyword_score + punctuation_score
        return round(total_score, 2)

    def find_best_clips(self, transcript_data: Dict[str, Any], max_clips: int = 5) -> List[Dict[str, Any]]:
        """Groups transcript segments into coherent, high-scoring candidate clips within target duration."""
        segments = transcript_data.get("segments", [])
        if not segments:
            # Fallback if no speech was detected: split duration evenly
            return []

        candidates = []
        n = len(segments)

        for i in range(n):
            current_text_parts = []
            start_time = segments[i]["start"]
            total_words = 0

            for j in range(i, n):
                seg = segments[j]
                current_text_parts.append(seg["text"])
                total_words += len(seg.get("words", seg["text"].split()))
                end_time = seg["end"]
                duration = end_time - start_time

                if self.min_duration <= duration <= self.max_duration:
                    combined_text = " ".join(current_text_parts)
                    score = self.calculate_segment_score(combined_text, duration, total_words)
                    
                    # Create a catchy title / hook from the first sentence
                    first_sentence = combined_text.split(".")[0].split("?")[0].strip()
                    title = first_sentence[:60] if first_sentence else f"Clip {round(start_time)}s-{round(end_time)}s"

                    candidates.append({
                        "start": start_time,
                        "end": end_time,
                        "duration": round(duration, 2),
                        "score": score,
                        "text": combined_text,
                        "title": title
                    })
                elif duration > self.max_duration:
                    break

        # Sort candidates by score descending
        candidates.sort(key=lambda x: x["score"], reverse=True)

        # Select non-overlapping clips (with at least 5s margin)
        selected_clips = []
        for cand in candidates:
            overlaps = False
            for sel in selected_clips:
                # Check overlap
                if not (cand["end"] < sel["start"] - 5.0 or cand["start"] > sel["end"] + 5.0):
                    overlaps = True
                    break
            if not overlaps:
                selected_clips.append(cand)
                if len(selected_clips) >= max_clips:
                    break

        # Sort selected clips chronologically
        selected_clips.sort(key=lambda x: x["start"])
        return selected_clips
