import os
import sys
import types
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.utils.self_check import SelfChecker


class TestGpuCheckTorchVariant(unittest.TestCase):
    def setUp(self):
        self.root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        self.checker = SelfChecker(self.root_dir)
        self._orig_torch = sys.modules.get("torch")

    def tearDown(self):
        if self._orig_torch is None:
            sys.modules.pop("torch", None)
        else:
            sys.modules["torch"] = self._orig_torch

    def test_cpu_only_build_reports_cpu_only(self):
        fake_torch = types.SimpleNamespace()
        fake_torch.__version__ = "2.6.0+cpu"
        fake_torch.version = types.SimpleNamespace(cuda=None)
        fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
        sys.modules["torch"] = fake_torch

        result = self.checker.check_gpu()
        self.assertEqual(result["status"], "warning")
        self.assertIn("CPU-only", result["message"])
        self.assertIn("CUDA 构建: 无", result["message"])

    def test_cuda_build_without_device_reports_build(self):
        fake_torch = types.SimpleNamespace()
        fake_torch.__version__ = "2.6.0+cu124"
        fake_torch.version = types.SimpleNamespace(cuda="12.4")
        fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
        sys.modules["torch"] = fake_torch

        result = self.checker.check_gpu()
        self.assertEqual(result["status"], "warning")
        self.assertIn("CUDA 构建: 12.4", result["message"])
        self.assertIn("未检测到可用 CUDA 设备", result["message"])


if __name__ == "__main__":
    unittest.main()

