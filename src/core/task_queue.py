import queue
import logging
import threading
from typing import Optional, Any

logger = logging.getLogger(__name__)

class TaskQueue:
    """
    A bounded queue for audio tasks with backpressure support.
    Decouples generation from playback.
    """

    def __init__(
        self,
        high_watermark: int = 3,
        low_watermark: int = 1,
        high_watermark_sec: Optional[float] = None,
        low_watermark_sec: Optional[float] = None,
    ):
        """
        Initializes the TaskQueue.
        
        Args:
            high_watermark: The maximum number of items in the queue before generation should pause.
            low_watermark: The number of items in the queue when generation can resume.
        """
        self.queue = queue.Queue()
        self.high_watermark = high_watermark
        self.low_watermark = low_watermark
        self.high_watermark_sec = high_watermark_sec
        self.low_watermark_sec = low_watermark_sec
        
        # Event to signal when the queue has space for more items
        self.can_generate = threading.Event()
        self.can_generate.set() # Initially we can generate
        
        # Lock for thread-safe state management
        self._lock = threading.Lock()
        
        self.total_queued = 0
        self.total_processed = 0
        self._buffered_seconds = 0.0

    def configure(
        self,
        high_watermark: int,
        low_watermark: int,
        high_watermark_sec: Optional[float] = None,
        low_watermark_sec: Optional[float] = None,
    ):
        with self._lock:
            self.high_watermark = high_watermark
            self.low_watermark = low_watermark
            self.high_watermark_sec = high_watermark_sec
            self.low_watermark_sec = low_watermark_sec

            current_size = self.queue.qsize()
            should_pause = current_size >= self.high_watermark
            if (self.high_watermark_sec is not None) and (self._buffered_seconds >= self.high_watermark_sec):
                should_pause = True

            if should_pause:
                self.can_generate.clear()
            else:
                self.can_generate.set()

    def _get_duration_sec(self, item: Any) -> float:
        try:
            if isinstance(item, dict):
                v = item.get("duration_sec")
                if isinstance(v, (int, float)):
                    return float(v)

            if isinstance(item, tuple) and len(item) >= 2:
                audio = item[0]
                sr = item[1]
                if sr:
                    return float(len(audio)) / float(sr)
        except Exception:
            return 0.0
        return 0.0

    def buffered_seconds(self) -> float:
        with self._lock:
            return float(self._buffered_seconds)

    def put(self, item: Any):
        """
        Adds an item to the queue. Blocks if the queue is at high watermark.
        """
        self.queue.put(item)
        
        with self._lock:
            self.total_queued += 1
            current_size = self.queue.qsize()
            self._buffered_seconds += self._get_duration_sec(item)
            
            should_pause = current_size >= self.high_watermark
            if (self.high_watermark_sec is not None) and (self._buffered_seconds >= self.high_watermark_sec):
                should_pause = True

            if should_pause:
                if self.can_generate.is_set():
                    logger.info(
                        f"Backpressure: High watermark reached (items={current_size}, buffered_sec={self._buffered_seconds:.1f}). Pausing generation."
                    )
                    self.can_generate.clear()

    def get(self, block: bool = True, timeout: Optional[float] = None) -> Any:
        """
        Removes and returns an item from the queue.
        Signals backpressure to resume if the size drops to low watermark.
        """
        item = self.queue.get(block=block, timeout=timeout)
        
        with self._lock:
            self.total_processed += 1
            current_size = self.queue.qsize()
            self._buffered_seconds = max(0.0, self._buffered_seconds - self._get_duration_sec(item))
            
            should_resume = current_size <= self.low_watermark
            if (self.low_watermark_sec is not None) and (self._buffered_seconds <= self.low_watermark_sec):
                should_resume = True

            if should_resume:
                if not self.can_generate.is_set():
                    logger.info(
                        f"Backpressure: Low watermark reached (items={current_size}, buffered_sec={self._buffered_seconds:.1f}). Resuming generation."
                    )
                    self.can_generate.set()
        
        return item

    def wait_for_capacity(self, timeout: Optional[float] = None) -> bool:
        """
        Waits until the queue has capacity (below low watermark).
        Returns True if capacity is available, False if timeout.
        """
        return self.can_generate.wait(timeout=timeout)

    def qsize(self) -> int:
        return self.queue.qsize()

    def empty(self) -> bool:
        return self.queue.empty()

    def get_nowait(self) -> Any:
        return self.queue.get_nowait()

    def clear(self):
        """
        Clears the queue and resets signals.
        """
        with self._lock:
            while not self.queue.empty():
                try:
                    self.queue.get_nowait()
                except queue.Empty:
                    break
            self.can_generate.set()
            self._buffered_seconds = 0.0
            logger.debug("TaskQueue cleared.")
