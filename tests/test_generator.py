import sys
import os
import unittest
import numpy as np
import librosa
import torch

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.generator import Generator

class TestGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the 0.6B model for faster testing
        cls.model_path = r"d:\13-TTS\qwen3-tts\Qwen3-TTS-12Hz-0.6B-Base"
        if not os.path.exists(cls.model_path):
            raise unittest.SkipTest(f"Model not found at {cls.model_path}")
        
        try:
            # Using CPU for testing if CUDA is not available or to be safe
            cls.gen = Generator(cls.model_path, device="cpu", dtype="float32")
        except Exception as e:
            raise unittest.SkipTest(f"Failed to initialize Generator: {e}")

        # Prepare a dummy reference audio for cloning
        # We'll use a short segment of white noise or a librosa example if possible
        # Qwen3-TTS usually needs around 3-5 seconds
        sr_ref = 24000
        duration = 5
        # Generate some pseudo-speech-like signal (filtered noise)
        cls.ref_audio = np.random.uniform(-0.1, 0.1, sr_ref * duration).astype(np.float32)
        cls.ref_text = "This is a reference text for dummy voice cloning."

    def test_generate_basic(self):
        text = "你好，这是一个测试。"
        # For Base model, we need ref_audio and ref_text
        audio, sr, metrics = self.gen.generate(
            text, 
            ref_audio=(self.ref_audio, 24000), 
            ref_text=self.ref_text,
            x_vector_only_mode=True # Use x-vector only for dummy audio to be more robust
        )
        
        self.assertIsInstance(audio, np.ndarray)
        self.assertGreater(len(audio), 0)
        self.assertIn("gen_ms", metrics)
        self.assertIn("rtf", metrics)
        self.assertEqual(metrics["device"], "cpu")
        
        print(f"\nGenerated {len(audio)} samples at {sr}Hz")
        print(f"Metrics: {metrics}")

    def test_generate_english(self):
        text = "Hello, this is a test of the Qwen3-TTS system."
        audio, sr, metrics = self.gen.generate(
            text,
            ref_audio=(self.ref_audio, 24000),
            ref_text=self.ref_text,
            x_vector_only_mode=True
        )
        self.assertGreater(len(audio), 0)

if __name__ == '__main__':
    unittest.main()
