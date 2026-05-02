import unittest
from unittest.mock import MagicMock, patch
import numpy as np
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.audio_player import AudioPlayer

class TestAudioPlayer(unittest.TestCase):

    @patch('sounddevice.query_devices')
    def test_list_output_devices(self, mock_query):
        # Mock devices
        mock_query.return_value = [
            {'name': 'Device 1', 'max_output_channels': 0}, # Input
            {'name': 'Device 2', 'max_output_channels': 2}, # Output
            {'name': 'Device 3', 'max_output_channels': 1}, # Output
        ]
        
        player = AudioPlayer()
        devices = player.list_output_devices()
        
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0]['name'], 'Device 2')
        self.assertEqual(devices[1]['name'], 'Device 3')

    @patch('sounddevice.query_devices')
    def test_set_device(self, mock_query):
        mock_query.return_value = {'name': 'Selected Device', 'max_output_channels': 2}
        
        player = AudioPlayer()
        player.set_device(1)
        
        self.assertEqual(player.current_device_index, 1)
        self.assertEqual(player.current_device_name, 'Selected Device')

    @patch('sounddevice.play')
    @patch('sounddevice.query_devices')
    def test_play_stop(self, mock_query, mock_play):
        mock_query.return_value = {'name': 'Default', 'max_output_channels': 2}
        
        player = AudioPlayer()
        audio = np.zeros(1000)
        sr = 24000
        
        player.play(audio, sr)
        self.assertTrue(player.is_playing)
        mock_play.assert_called_once()
        
        with patch('sounddevice.stop') as mock_stop:
            player.stop()
            self.assertFalse(player.is_playing)
            mock_stop.assert_called_once()

if __name__ == '__main__':
    unittest.main()
