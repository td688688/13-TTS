import unittest
import time
import os
import sys

# Add root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.mode_controller import ModeController, GenerationMode

class TestModeController(unittest.TestCase):
    def setUp(self):
        self.controller = ModeController(cooldown_sec=1)

    def test_initial_mode(self):
        self.assertEqual(self.controller.current_mode, GenerationMode.REALTIME_PREFER)

    def test_manual_switch(self):
        self.controller.set_mode(GenerationMode.PREGEN_PREFER, "Manual")
        self.assertEqual(self.controller.current_mode, GenerationMode.PREGEN_PREFER)

    def test_cooldown(self):
        # Initial switch (not manual/force) - actually our setup is REALTIME_PREFER
        self.controller.set_mode(GenerationMode.PREGEN_PREFER, "Automatic")
        self.assertEqual(self.controller.current_mode, GenerationMode.PREGEN_PREFER)
        
        # Immediate switch back should be ignored due to cooldown
        self.controller.set_mode(GenerationMode.REALTIME_PREFER, "Automatic")
        self.assertEqual(self.controller.current_mode, GenerationMode.PREGEN_PREFER)
        
        # Wait for cooldown
        time.sleep(1.1)
        self.controller.set_mode(GenerationMode.REALTIME_PREFER, "Automatic")
        self.assertEqual(self.controller.current_mode, GenerationMode.REALTIME_PREFER)

    def test_performance_evaluation(self):
        # RTF < 0.8: No suggestion
        suggestion = self.controller.evaluate_performance({"rtf": 0.5})
        self.assertIsNone(suggestion)
        self.assertEqual(self.controller.current_mode, GenerationMode.REALTIME_PREFER)
        
        # RTF >= 0.8: Suggestion
        suggestion = self.controller.evaluate_performance({"rtf": 0.9})
        self.assertIsNotNone(suggestion)
        self.assertIn("建议切换", suggestion)
        self.assertEqual(self.controller.current_mode, GenerationMode.REALTIME_PREFER)
        
        # RTF >= 1.0: Force switch
        suggestion = self.controller.evaluate_performance({"rtf": 1.1})
        self.assertIsNone(suggestion) # Already switched
        self.assertEqual(self.controller.current_mode, GenerationMode.PREGEN_PREFER)

    def test_handle_error_oom(self):
        error = Exception("CUDA out of memory")
        switched = self.controller.handle_error(error)
        self.assertTrue(switched)
        self.assertEqual(self.controller.current_mode, GenerationMode.PREGEN_PREFER)

    def test_handle_error_other(self):
        error = Exception("Some other error")
        switched = self.controller.handle_error(error)
        self.assertFalse(switched)
        self.assertEqual(self.controller.current_mode, GenerationMode.REALTIME_PREFER)

    def test_window_size(self):
        self.assertEqual(self.controller.get_window_size(), 50)
        self.controller.set_mode(GenerationMode.PREGEN_PREFER)
        self.assertEqual(self.controller.get_window_size(), 200)

if __name__ == "__main__":
    unittest.main()
