import sys
import os
import unittest

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.text_segmenter import TextSegmenter, WindowedScheduler

class TestTextSegmenter(unittest.TestCase):
    def setUp(self):
        self.segmenter = TextSegmenter(hard_limit=20)

    def test_basic_split(self):
        text = "你好。我是语音助手！很高兴见到你；请问有什么可以帮您的吗？"
        chunks = list(self.segmenter.split(text))
        expected = ["你好。", "我是语音助手！", "很高兴见到你；", "请问有什么可以帮您的吗？"]
        self.assertEqual(chunks, expected)

    def test_english_split(self):
        text = "Hello! I am a TTS assistant. Nice to meet you; how can I help?"
        chunks = list(self.segmenter.split(text))
        expected = ["Hello!", "I am a TTS assistant.", "Nice to meet you;", "how can I help?"]
        self.assertEqual(chunks, expected)

    def test_newline_split(self):
        text = "第一行\n第二行\n\n第三行"
        chunks = list(self.segmenter.split(text))
        # \n is kept in our regex pattern
        expected = ["第一行\n", "第二行\n", "第三行"]
        self.assertEqual(chunks, expected)

    def test_hard_limit(self):
        # A long sentence without punctuation
        text = "这是一个非常长且没有任何标点符号的句子我们看看它是否会被硬切分到二十个字符以内从而保证内存安全"
        chunks = list(self.segmenter.split(text))
        for chunk in chunks:
            self.assertTrue(len(chunk) <= 20)
        self.assertTrue(len(chunks) > 1)

    def test_mixed_punctuation(self):
        text = "好的，没问题。我们将开始！准备好了吗？"
        chunks = list(self.segmenter.split(text))
        expected = ["好的，", "没问题。", "我们将开始！", "准备好了吗？"]
        self.assertEqual(chunks, expected)

    def test_empty_input(self):
        self.assertEqual(list(self.segmenter.split("")), [])
        self.assertEqual(list(self.segmenter.split(None)), [])

class TestWindowedScheduler(unittest.TestCase):
    def setUp(self):
        # Use a segmenter with no hard limit for simplicity in scheduler testing
        segmenter = TextSegmenter(hard_limit=1000)
        self.scheduler = WindowedScheduler(segmenter=segmenter, target_chars=50)

    def test_scheduling(self):
        text = "句子一。句子二。句子三。句子四。句子五。" # each is ~4 chars
        # Total chars ~ 20. 50 target chars should put all in one window.
        windows = list(self.scheduler.schedule(text))
        self.assertEqual(len(windows), 1)
        self.assertEqual(len(windows[0]), 5)

    def test_scheduling_overflow(self):
        # Each sentence is about 15 chars. Target is 30.
        text = "这是一个比较长的句子一。这是第二个比较长的句子。这是第三个句子。这是第四个句子。"
        self.scheduler.target_chars = 30
        windows = list(self.scheduler.schedule(text))
        
        # Window 1: Sentence 1 + 2 (~30 chars)
        # Window 2: Sentence 3 + 4 (~30 chars)
        self.assertTrue(len(windows) >= 2)
        for window in windows:
            content = "".join(window)
            # Window might slightly exceed target because we don't split segments
            # but it should stay reasonable
            self.assertTrue(len(content) > 0)

if __name__ == '__main__':
    unittest.main()
