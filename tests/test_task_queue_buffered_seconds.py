import os
import sys
import unittest

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.task_queue import TaskQueue


class TestTaskQueueBufferedSeconds(unittest.TestCase):
    def test_buffered_seconds_tracks_put_get(self):
        q = TaskQueue(high_watermark=10, low_watermark=1, high_watermark_sec=2.0, low_watermark_sec=1.0)
        a1 = np.zeros(24000, dtype=np.float32)
        a2 = np.zeros(24000, dtype=np.float32)

        q.put({"audio": a1, "sr": 24000, "duration_sec": 1.0})
        self.assertAlmostEqual(q.buffered_seconds(), 1.0, places=3)
        self.assertTrue(q.can_generate.is_set())

        q.put({"audio": a2, "sr": 24000, "duration_sec": 1.2})
        self.assertAlmostEqual(q.buffered_seconds(), 2.2, places=3)
        self.assertFalse(q.can_generate.is_set())

        item = q.get(timeout=0.1)
        self.assertIsNotNone(item)
        self.assertAlmostEqual(q.buffered_seconds(), 1.2, places=3)


if __name__ == "__main__":
    unittest.main()
