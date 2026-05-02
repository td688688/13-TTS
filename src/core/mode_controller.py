import logging
import time
from enum import Enum
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class GenerationMode(Enum):
    REALTIME_PREFER = "realtime_prefer" # 短 chunk, 追求低延迟
    PREGEN_PREFER = "pregen_prefer"     # 窗口化预生成, 追求稳定性

class ModeController:
    """
    Manages the generation mode and handles switching logic based on performance and errors.
    """
    def __init__(self, initial_mode: GenerationMode = GenerationMode.REALTIME_PREFER, 
                 cooldown_sec: int = 30):
        self._current_mode = initial_mode
        self._cooldown_sec = cooldown_sec
        self._last_switch_time = 0
        self._switch_reason = ""
        
        # Performance thresholds
        self.RTF_THRESHOLD_SUGGEST = 0.8 # RTF > 0.8 suggests switching to pregen
        self.RTF_THRESHOLD_FORCE = 1.0   # RTF > 1.0 forces switching to pregen
        
    @property
    def current_mode(self) -> GenerationMode:
        return self._current_mode

    def set_mode(self, mode: GenerationMode, reason: str = "Manual"):
        """Explicitly set the mode."""
        if mode == self._current_mode:
            return
            
        now = time.time()
        # Don't apply cooldown to manual switches or forced switches (OOM etc)
        is_manual = "Manual" in reason
        is_force = "Force" in reason
        
        if not (is_manual or is_force) and (now - self._last_switch_time < self._cooldown_sec):
            logger.debug(f"Ignoring mode switch to {mode.value} due to cooldown ({now - self._last_switch_time:.1f}s)")
            return

        old_mode = self._current_mode
        self._current_mode = mode
        self._last_switch_time = now
        self._switch_reason = reason
        logger.info(f"Mode switched from {old_mode.value} to {mode.value}. Reason: {reason}")

    def evaluate_performance(self, metrics: Dict[str, Any]) -> Optional[str]:
        """
        Evaluates metrics and returns a suggestion if a mode switch is recommended.
        """
        rtf = metrics.get("rtf", 0)
        
        if self._current_mode == GenerationMode.REALTIME_PREFER:
            if rtf >= self.RTF_THRESHOLD_FORCE:
                self.set_mode(GenerationMode.PREGEN_PREFER, f"Force: High RTF ({rtf:.2f})")
                return None # Already switched
            elif rtf >= self.RTF_THRESHOLD_SUGGEST:
                return f"性能下降 (RTF: {rtf:.2f})。建议切换到预生成模式以保证播放流畅。"
        
        return None

    def handle_error(self, error: Exception) -> bool:
        """
        Handle errors that might trigger a mode switch (e.g., OOM).
        Returns True if a switch occurred.
        """
        error_str = str(error).lower()
        if "out of memory" in error_str or "cuda" in error_str or "allocat" in error_str:
            self.set_mode(GenerationMode.PREGEN_PREFER, f"Force: GPU Error/OOM ({error})")
            return True
        return False

    def get_window_size(self) -> int:
        """Returns the target window size based on current mode."""
        if self._current_mode == GenerationMode.REALTIME_PREFER:
            return 50 # Small chunks for low latency
        else:
            return 200 # Larger windows for stability
