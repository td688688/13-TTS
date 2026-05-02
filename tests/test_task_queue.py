import unittest
import threading
import time
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.task_queue import TaskQueue

class TestTaskQueue(unittest.TestCase):

    def test_backpressure(self):
        # Small queue for testing
        tq = TaskQueue(high_watermark=2, low_watermark=1)
        
        self.assertTrue(tq.can_generate.is_set())
        
        # Put 1 item
        tq.put("item1")
        self.assertTrue(tq.can_generate.is_set())
        
        # Put 2nd item -> should trigger backpressure
        tq.put("item2")
        self.assertFalse(tq.can_generate.is_set())
        
        # Get 1 item -> size is 1, which is low_watermark -> should resume
        tq.get()
        self.assertTrue(tq.can_generate.is_set())

    def test_wait_for_capacity(self):
        tq = TaskQueue(high_watermark=1, low_watermark=0)
        tq.put("item1")
        self.assertFalse(tq.can_generate.is_set())
        
        start_time = time.time()
        
        def delayed_get():
            time.sleep(0.5)
            tq.get()
            
        threading.Thread(target=delayed_get).start()
        
        # This should block until delayed_get finishes
        has_capacity = tq.wait_for_capacity(timeout=2)
        
        self.assertTrue(has_capacity)
        self.assertGreaterEqual(time.time() - start_time, 0.4)

if __name__ == '__main__':
    unittest.main()
