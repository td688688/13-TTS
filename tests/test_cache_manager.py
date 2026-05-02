import unittest
import os
import shutil
import numpy as np
import time
import sys

# Add root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.cache_manager import CacheManager

class TestCacheManager(unittest.TestCase):
    def setUp(self):
        self.test_dir = os.path.join(os.path.dirname(__file__), "test_cache")
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
        os.makedirs(self.test_dir)
        # Small quota for testing: 0.5 MB
        self.cm = CacheManager(self.test_dir, quota_mb=0.5)

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_save_and_delete(self):
        sr = 24000
        audio = np.zeros(2400, dtype=np.float32)
        
        path = self.cm.save_audio(audio, sr, "test.wav")
        self.assertTrue(os.path.exists(path))
        self.assertGreater(self.cm._current_size, 0)
        
        self.cm.delete_file(path)
        self.assertFalse(os.path.exists(path))
        self.assertEqual(self.cm._current_size, 0)

    def test_quota_enforcement(self):
        sr = 24000
        # 100,000 samples * 4 bytes = 400,000 bytes (0.38 MB)
        # Actual file size will be 200,000 bytes (0.19 MB)
        audio = np.zeros(100000, dtype=np.float32)
        
        # p1 fits
        p1 = self.cm.save_audio(audio, sr, "1.wav")
        self.assertTrue(os.path.exists(p1))
        
        # p2: current (0.19MB) + estimated (0.38MB) = 0.57MB > 0.5MB
        # Triggers cleanup of p1
        time.sleep(0.1) # Ensure different mtime
        p2 = self.cm.save_audio(audio, sr, "2.wav")
        
        self.assertFalse(os.path.exists(p1))
        self.assertTrue(os.path.exists(p2))
        
        # Check current size is within quota
        self.assertLessEqual(self.cm._current_size, self.cm.quota_bytes)

    def test_clear_all(self):
        audio = np.zeros(1000, dtype=np.float32)
        self.cm.save_audio(audio, 24000, "1.wav")
        self.cm.save_audio(audio, 24000, "2.wav")
        self.assertEqual(len(os.listdir(self.test_dir)), 2)
        
        self.cm.clear_all()
        self.assertEqual(len(os.listdir(self.test_dir)), 0)
        self.assertEqual(self.cm._current_size, 0)

if __name__ == "__main__":
    unittest.main()
