import logging
import sounddevice as sd
import numpy as np
from typing import List, Dict, Optional, Any

logger = logging.getLogger(__name__)

class AudioPlayer:
    """
    Handles audio playback using sounddevice.
    Supports device enumeration, playback, and stopping.
    """

    def __init__(self):
        self.current_device_index: Optional[int] = None
        self.is_playing = False
        
        # Initialize with default device if possible
        try:
            default_device = sd.query_devices(kind='output')
            if default_device:
                self.current_device_index = default_device['index']
        except Exception as e:
            logger.warning(f"Could not determine default output device: {e}")

    def list_output_devices(self) -> List[Dict[str, Any]]:
        """
        Lists available output devices.
        
        Returns:
            List of dictionaries containing device info (index, name, channels).
        """
        devices = []
        try:
            device_list = sd.query_devices()
            for i, dev in enumerate(device_list):
                if dev['max_output_channels'] > 0:
                    devices.append({
                        'index': i,
                        'name': dev['name'],
                        'channels': dev['max_output_channels'],
                        'default': i == sd.default.device[1]
                    })
        except Exception as e:
            logger.error(f"Failed to list audio devices: {e}")
        return devices

    def set_device(self, index: int):
        """
        Sets the current output device.
        
        Args:
            index: The device index from sounddevice.
        """
        try:
            # Verify device exists and is an output device
            dev_info = sd.query_devices(index, kind='output')
            self.current_device_index = index
            logger.info(f"Audio output device set to: {dev_info['name']} (index: {index})")
        except Exception as e:
            logger.error(f"Failed to set audio device to index {index}: {e}")
            raise

    def play(self, audio_data: np.ndarray, sample_rate: int):
        """
        Plays the provided audio data.
        
        Args:
            audio_data: Numpy array of audio samples (float32).
            sample_rate: The sample rate of the audio.
        """
        if self.is_playing:
            logger.warning("Already playing audio. Overlapping playback might occur if not stopped.")

        try:
            self.is_playing = True
            sd.play(audio_data, samplerate=sample_rate, device=self.current_device_index)
            logger.info(f"Started playback on device index {self.current_device_index}")
        except Exception as e:
            self.is_playing = False
            logger.error(f"Playback failed: {e}")
            raise

    def stop(self):
        """
        Stops all current playback.
        """
        try:
            sd.stop()
            self.is_playing = False
            logger.info("Playback stopped.")
        except Exception as e:
            logger.error(f"Failed to stop playback: {e}")

    def wait(self):
        """
        Waits for current playback to finish.
        """
        try:
            sd.wait()
            self.is_playing = False
        except Exception as e:
            logger.error(f"Error while waiting for playback: {e}")

    @property
    def current_device_name(self) -> str:
        if self.current_device_index is not None:
            try:
                return sd.query_devices(self.current_device_index)['name']
            except:
                pass
        return "Unknown"
