import os
import time
import torch
import logging
import numpy as np
from typing import Optional, Dict, Any, Tuple, List
from qwen_tts import Qwen3TTSModel

logger = logging.getLogger(__name__)

class Generator:
    """
    Wrapper for Qwen3-TTS inference.
    Handles model loading, generation, and metrics collection.
    """

    def __init__(self, model_path: str, device: str = "auto", dtype: str = "auto"):
        """
        Initializes the generator with a specific model.
        
        Args:
            model_path: Path to the model directory.
            device: 'auto', 'cuda', or 'cpu'.
            dtype: 'float32', 'float16', or 'bfloat16'.
        """
        self.model_path = model_path
        self.device = self._detect_device(device)
        self.dtype = self._parse_dtype(dtype)
        self.model = None
        
        logger.info(f"Initializing Generator with model: {model_path} on device: {self.device} with dtype: {self.dtype}")
        self._load_model()

    def _detect_device(self, preferred: str) -> str:
        if preferred != "auto":
            return preferred
        return "cuda" if torch.cuda.is_available() else "cpu"

    def _parse_dtype(self, dtype_str: str) -> torch.dtype:
        if dtype_str == "auto":
            if self.device == "cuda":
                return torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
            return torch.float32
        if dtype_str == "float16":
            return torch.float16
        elif dtype_str == "bfloat16":
            return torch.bfloat16
        return torch.float32

    def _load_model(self):
        try:
            start_time = time.time()
            attn_impl = "sdpa" if self.device == "cuda" else None
            try:
                self.model = Qwen3TTSModel.from_pretrained(
                    self.model_path,
                    device_map=self.device,
                    dtype=self.dtype,
                    attn_implementation=attn_impl,
                )
            except Exception as e:
                if attn_impl is None:
                    raise
                logger.warning(f"attn_implementation={attn_impl} 加载失败，将回退到默认 attention。原因: {e}")
                self.model = Qwen3TTSModel.from_pretrained(
                    self.model_path,
                    device_map=self.device,
                    dtype=self.dtype,
                    attn_implementation=None,
                )
            load_ms = (time.time() - start_time) * 1000
            logger.info(f"Model loaded successfully in {load_ms:.2f}ms")
        except Exception as e:
            logger.error(f"Failed to load model from {self.model_path}: {e}")
            raise

    def generate(self, text: str, voice_id: Optional[str] = None, **kwargs) -> Tuple[np.ndarray, int, Dict[str, Any]]:
        """
        Generates audio from text.
        
        Args:
            text: The input text.
            voice_id: Optional voice ID for cloning (not implemented in this story).
            **kwargs: Additional generation arguments (top_k, top_p, temperature, etc.)
            
        Returns:
            Tuple containing:
                - audio_data: numpy array of PCM data (float32)
                - sample_rate: the sample rate of generated audio
                - metrics: dictionary with gen_ms, rtf, device, etc.
        """
        if not self.model:
            raise RuntimeError("Model not loaded")

        logger.info(f"Generating audio for text: {text[:50]}...")
        
        start_time = time.time()
        try:
            # Handle different model types
            mt = self.model.model.tts_model_type
            
            with torch.inference_mode():
                if mt == "base":
                    if 'ref_audio' not in kwargs:
                        raise ValueError("Base model requires 'ref_audio' for voice cloning.")

                    xvec_only = bool(kwargs.get("x_vector_only_mode", False))
                    ref_text = kwargs.get("ref_text")
                    if (not xvec_only) and (ref_text is None or ref_text == ""):
                        kwargs["x_vector_only_mode"] = True
                        kwargs["ref_text"] = None
                        logger.warning("ref_text 缺失，已自动切换为 x_vector_only_mode=True（仅用音色向量兜底）")
                    
                    wavs, sr = self.model.generate_voice_clone(
                        text=text,
                        **kwargs
                    )
                elif mt == "custom_voice":
                    speaker = kwargs.get('speaker', 'Vivian')
                    wavs, sr = self.model.generate_custom_voice(
                        text=text,
                        speaker=speaker,
                        **kwargs
                    )
                elif mt == "voice_design":
                    instruct = kwargs.get('instruct', 'Normal voice')
                    wavs, sr = self.model.generate_voice_design(
                        text=text,
                        instruct=instruct,
                        **kwargs
                    )
                else:
                    raise ValueError(f"Unsupported model type: {mt}")

            audio_data = wavs[0] # Take first result
            gen_ms = (time.time() - start_time) * 1000
            
            # Calculate RTF
            audio_duration_sec = len(audio_data) / sr
            rtf = (gen_ms / 1000) / audio_duration_sec if audio_duration_sec > 0 else 0
            
            metrics = {
                "gen_ms": gen_ms,
                "rtf": rtf,
                "device": self.device,
                "text_len": len(text),
                "audio_duration_sec": audio_duration_sec,
                "model_type": mt
            }
            
            logger.info(f"Generation complete: {gen_ms:.2f}ms, audio: {audio_duration_sec:.2f}s @ {sr}Hz, RTF: {rtf:.4f}")
            return audio_data, sr, metrics
            
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise
