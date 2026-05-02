import re
import logging
from typing import Generator, List, Optional

logger = logging.getLogger(__name__)

class TextSegmenter:
    """
    Handles text segmentation for TTS to avoid processing large texts all at once.
    Splits text into smaller chunks based on punctuation and hard limits.
    """

    # Default punctuation for splitting (Chinese and English)
    DEFAULT_PUNCTUATION = r'([。！？；，.!?;,\n])'
    
    # Hard limit for a single segment to prevent extremely long sentences without punctuation.
    # 100-200 characters is usually a safe limit for most TTS models.
    HARD_LIMIT = 100

    def __init__(self, punctuation_pattern: Optional[str] = None, hard_limit: Optional[int] = None):
        self.punctuation_pattern = punctuation_pattern or self.DEFAULT_PUNCTUATION
        self.hard_limit = hard_limit or self.HARD_LIMIT
        self._re_punct = re.compile(self.punctuation_pattern)

    def split(self, text: str) -> Generator[str, None, None]:
        """
        Splits the input text into chunks using punctuation and hard limits.
        Uses a generator to be memory-efficient with large texts.
        
        Args:
            text: The input text to split.
            
        Yields:
            str: A chunk of text ready for TTS.
        """
        if not text:
            return

        current_chunk = ""
        last_idx = 0
        try:
            for m in self._re_punct.finditer(text):
                part = text[last_idx:m.start()]
                punct = m.group(0)

                if part:
                    if current_chunk and len(current_chunk) + len(part) > self.hard_limit:
                        if current_chunk.strip():
                            yield from self._handle_hard_limit(current_chunk)
                        current_chunk = part
                    else:
                        current_chunk += part

                current_chunk += punct
                if current_chunk.strip():
                    yield from self._handle_hard_limit(current_chunk)
                current_chunk = ""
                last_idx = m.end()
        except Exception as e:
            logger.error(f"Failed to split text: {e}")
            yield text
            return

        tail = text[last_idx:]
        if tail:
            if current_chunk and len(current_chunk) + len(tail) > self.hard_limit:
                if current_chunk.strip():
                    yield from self._handle_hard_limit(current_chunk)
                current_chunk = tail
            else:
                current_chunk += tail

        if current_chunk.strip():
            yield from self._handle_hard_limit(current_chunk)

    def _handle_hard_limit(self, segment: str) -> Generator[str, None, None]:
        """
        Ensures a segment does not exceed the hard limit by splitting it if necessary.
        """
        # Strip leading whitespace and trailing spaces (keep newlines/punctuation)
        segment = segment.lstrip()
        segment = re.sub(r' +$', '', segment)
        
        if not segment:
            return

        # Allow a small overflow for punctuation (e.g., 10% or at least 5 chars)
        overflow_limit = max(self.hard_limit + 5, int(self.hard_limit * 1.1))

        if len(segment) <= overflow_limit:
            yield segment
        else:
            logger.warning(f"Segment exceeds hard limit ({len(segment)} > {self.hard_limit}), forcing split.")
            # Hard split for truly long segments
            for i in range(0, len(segment), self.hard_limit):
                chunk = segment[i:i + self.hard_limit]
                if chunk:
                    yield chunk

class WindowedScheduler:
    """
    Groups text segments into 'windows' to optimize TTS inference.
    Targeting 20-45 seconds of speech per window.
    """
    
    # Target character count per window (rough estimate: 5 chars/sec -> 30 sec = 150 chars)
    TARGET_WINDOW_CHARS = 200

    def __init__(self, segmenter: Optional[TextSegmenter] = None, target_chars: Optional[int] = None):
        self.segmenter = segmenter or TextSegmenter()
        self.target_chars = target_chars or self.TARGET_WINDOW_CHARS

    def schedule(self, text: str) -> Generator[List[str], None, None]:
        """
        Takes a long text, segments it, and groups segments into windows.
        
        Yields:
            List[str]: A list of segments forming one window.
        """
        current_window = []
        current_len = 0
        
        try:
            for segment in self.segmenter.split(text):
                if current_window and current_len + len(segment) > self.target_chars:
                    yield current_window
                    current_window = [segment]
                    current_len = len(segment)
                else:
                    current_window.append(segment)
                    current_len += len(segment)
        except Exception as e:
            logger.error(f"Scheduling error: {e}")
            if current_window:
                yield current_window
            return
                
        if current_window:
            yield current_window
