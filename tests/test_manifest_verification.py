import os
import json
import unittest
import sys
import logging

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.utils.self_check import SelfChecker

class TestManifestVerification(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(level=logging.DEBUG)
        self.root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        self.checker = SelfChecker(self.root_dir)
        self.models_path = os.path.join(self.root_dir, 'qwen3-tts')
        self.manifest_path = os.path.join(self.models_path, 'manifest.json')
        
        # Backup manifest once for the whole test class if possible, but setUp is per test.
        # Let's just read the original data once.
        with open(self.manifest_path, 'r', encoding='utf-8') as f:
            self.original_manifest_content = f.read()

    def tearDown(self):
        # Always restore manifest after each test
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            f.write(self.original_manifest_content)

    def test_pass_verification(self):
        """Should pass if manifest and all files are correct."""
        result = self.checker.check_models()
        if result["status"] != "pass":
            print(f"\nDEBUG: result message: {result['message']}")
        self.assertEqual(result["status"], "pass")
        self.assertIn("模型资产完整", result["message"])

    def test_fail_on_missing_file(self):
        """Should fail if a file in manifest is missing."""
        original_data = json.loads(self.original_manifest_content)
            
        # Add a fake file to manifest
        fake_data = original_data.copy()
        fake_data["files"].append({
            "path": "non_existent_file.bin",
            "size": 1234,
            "md5": "d41d8cd98f00b204e9800998ecf8427e"
        })
        
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            json.dump(fake_data, f)
            
        result = self.checker.check_models()
        self.assertEqual(result["status"], "fail")
        self.assertIn("缺失文件", result["message"])

    def test_fail_on_size_mismatch(self):
        """Should fail if file size doesn't match manifest."""
        original_data = json.loads(self.original_manifest_content)
            
        # Find an existing file in manifest and change its size
        fake_data = original_data.copy()
        if fake_data["files"]:
            fake_data["files"][0]["size"] += 1
        
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            json.dump(fake_data, f)
            
        result = self.checker.check_models()
        self.assertEqual(result["status"], "fail")
        self.assertIn("损坏文件", result["message"])

if __name__ == '__main__':
    unittest.main()
