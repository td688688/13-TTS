import os
import sys
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.text_segmenter import TextSegmenter


class TestTextSegmenterStreaming(unittest.TestCase):
    def test_punctuation_preserved_as_segment_suffix(self):
        seg = TextSegmenter(hard_limit=50)
        text = "你好，世界！\nOK。再来一句。"
        parts = list(seg.split(text))
        self.assertTrue(parts)
        self.assertTrue(any(p.endswith("，") for p in parts))
        self.assertTrue(any(p.endswith("！") for p in parts))
        self.assertTrue(any(p.endswith("。") for p in parts))

    def test_hard_limit_enforced_on_no_punctuation(self):
        seg = TextSegmenter(hard_limit=100)
        text = "a" * 350
        parts = list(seg.split(text))
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(p) <= 110 for p in parts))


if __name__ == "__main__":
    unittest.main()
