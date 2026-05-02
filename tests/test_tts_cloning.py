import sys
import os
import numpy as np
import torch
import unittest

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.generator import Generator

class TestTTSCloning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model_path = r"d:\13-TTS\qwen3-tts\Qwen3-TTS-12Hz-0.6B-Base"
        if not os.path.exists(cls.model_path):
            raise unittest.SkipTest(f"Model not found at {cls.model_path}")
        
        # Using CPU for testing stability
        cls.gen = Generator(cls.model_path, device="cpu", dtype="float32")
        cls.sr_ref = 24000

    def create_dummy_audio(self, seed: int, duration: int = 5):
        np.random.seed(seed)
        # Generate some noise but with different seeds to simulate "different voices"
        return np.random.uniform(-0.1, 0.1, self.sr_ref * duration).astype(np.float32)

    def test_voice_differentiation(self):
        """
        Verify that different reference audios produce different output audios.
        This confirms the model is actually 'cloning' or at least influenced by the reference.
        """
        text = "这是一个克隆音色测试。"
        
        # Voice A
        ref_a = self.create_dummy_audio(seed=42)
        audio_a, sr, metrics_a = self.gen.generate(
            text, 
            ref_audio=(ref_a, self.sr_ref), 
            ref_text="Reference voice A.",
            x_vector_only_mode=True
        )
        
        # Voice B
        ref_b = self.create_dummy_audio(seed=123)
        audio_b, sr, metrics_b = self.gen.generate(
            text, 
            ref_audio=(ref_b, self.sr_ref), 
            ref_text="Reference voice B.",
            x_vector_only_mode=True
        )
        
        # Check that outputs are not identical
        # We check the first 1000 samples for difference
        limit = min(len(audio_a), len(audio_b), 1000)
        self.assertFalse(np.array_equal(audio_a[:limit], audio_b[:limit]), 
                        "Outputs from different reference audios should not be identical.")
        
        print(f"\nVoice A length: {len(audio_a)}")
        print(f"Voice B length: {len(audio_b)}")
        print(f"Root Mean Square Difference (first 1000 samples): {np.sqrt(np.mean((audio_a[:limit] - audio_b[:limit])**2))}")

if __name__ == '__main__':
    unittest.main()
