import os
import sys
import types
import unittest
from unittest import mock

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.utils.diagnostic import DiagnosticCollector


class TestDiagnosticSysinfoTorch(unittest.TestCase):
    def setUp(self):
        self.root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        self.collector = DiagnosticCollector(self.root_dir)
        self._orig_torch = sys.modules.get("torch")

    def tearDown(self):
        if self._orig_torch is None:
            sys.modules.pop("torch", None)
        else:
            sys.modules["torch"] = self._orig_torch

    def test_sysinfo_includes_torch_build_fields(self):
        fake_torch = types.SimpleNamespace()
        fake_torch.__version__ = "2.6.0+cu124"
        fake_torch.version = types.SimpleNamespace(cuda="12.4")
        fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
        sys.modules["torch"] = fake_torch

        info = self.collector.collect_sys_info()
        self.assertIn("torch", info)
        self.assertEqual(info["torch"]["version"], "2.6.0+cu124")
        self.assertEqual(info["torch"]["cuda_build"], "12.4")
        self.assertEqual(info["torch"]["cuda_available"], False)

    def test_sysinfo_torch_missing_sets_installed_false(self):
        sys.modules.pop("torch", None)

        real_import = __import__

        def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "torch":
                raise ImportError("No module named 'torch'")
            return real_import(name, globals, locals, fromlist, level)

        with mock.patch("builtins.__import__", side_effect=fake_import):
            info = self.collector.collect_sys_info()

        self.assertIn("torch", info)
        self.assertEqual(info["torch"]["installed"], False)


if __name__ == "__main__":
    unittest.main()
