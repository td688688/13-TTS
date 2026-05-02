import os
import logging
import shutil
from typing import List, Optional
import soundfile as sf
import numpy as np

logger = logging.getLogger(__name__)

class CacheManager:
    """
    Manages the disk cache for temporary audio files.
    Handles quota enforcement and cleanup.
    """
    def __init__(self, cache_dir: str, quota_mb: int = 1024):
        self.cache_dir = cache_dir
        self.quota_bytes = quota_mb * 1024 * 1024
        self._current_size = 0
        
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir, exist_ok=True)
            
        self._refresh_size()

    def _refresh_size(self):
        """Calculates the current size of the cache directory."""
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(self.cache_dir):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                # skip if it is symbolic link
                if not os.path.islink(fp):
                    total_size += os.path.getsize(fp)
        self._current_size = total_size
        logger.debug(f"Cache size refreshed: {self._current_size / (1024*1024):.2f} MB")

    @property
    def current_size_mb(self) -> float:
        return self._current_size / (1024 * 1024)

    def save_audio(self, audio: np.ndarray, sr: int, filename: str) -> Optional[str]:
        """
        Saves audio data to a file in the cache directory.
        Checks quota before saving.
        """
        # Estimate size (float32 is 4 bytes per sample)
        estimated_size = audio.nbytes
        
        if self._current_size + estimated_size > self.quota_bytes:
            logger.warning(f"Cache quota exceeded ({self.current_size_mb:.2f} MB). Triggering cleanup.")
            self._cleanup_oldest(estimated_size)
            
            # Re-check after cleanup
            if self._current_size + estimated_size > self.quota_bytes:
                logger.error("Failed to free enough space for new audio.")
                return None

        file_path = os.path.join(self.cache_dir, filename)
        try:
            sf.write(file_path, audio, sr)
            actual_size = os.path.getsize(file_path)
            self._current_size += actual_size
            return file_path
        except Exception as e:
            logger.error(f"Failed to save audio to cache: {e}")
            return None

    def delete_file(self, file_path: str):
        """Deletes a file from cache and updates size."""
        if not file_path or not os.path.exists(file_path):
            return
            
        try:
            size = os.path.getsize(file_path)
            os.remove(file_path)
            self._current_size -= size
            logger.debug(f"Deleted cache file: {file_path}. Current size: {self.current_size_mb:.2f} MB")
        except Exception as e:
            logger.error(f"Failed to delete cache file {file_path}: {e}")

    def clear_all(self):
        """Clears the entire cache directory."""
        try:
            for f in os.listdir(self.cache_dir):
                fp = os.path.join(self.cache_dir, f)
                if os.path.isfile(fp):
                    os.remove(fp)
            self._current_size = 0
            logger.info("Cache cleared.")
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")

    def _cleanup_oldest(self, required_bytes: int):
        """Deletes oldest files until enough space is freed."""
        files = []
        for f in os.listdir(self.cache_dir):
            fp = os.path.join(self.cache_dir, f)
            if os.path.isfile(fp):
                files.append((fp, os.path.getmtime(fp), os.path.getsize(fp)))
        
        # Sort by modification time (oldest first)
        files.sort(key=lambda x: x[1])
        
        freed = 0
        for fp, mtime, size in files:
            if self._current_size + required_bytes <= self.quota_bytes:
                break
            try:
                os.remove(fp)
                self._current_size -= size
                freed += size
                logger.info(f"Cleaned up old cache file: {fp}")
            except Exception as e:
                logger.error(f"Error cleaning up {fp}: {e}")
        
        logger.info(f"Cleanup finished. Freed {freed / (1024*1024):.2f} MB")
