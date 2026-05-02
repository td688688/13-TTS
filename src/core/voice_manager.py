import os
import json
import logging
import shutil
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class VoiceManager:
    """
    Manages the voice library, including persistence and metadata.
    Each voice consists of:
    - id: unique string
    - name: display name
    - ref_audio_path: path to the reference wav file
    - prompt_text: (optional) text content of the reference audio
    """
    def __init__(self, root_dir: str):
        self.root_dir = root_dir
        self.voices_dir = os.path.join(root_dir, "voices")
        self.metadata_file = os.path.join(self.voices_dir, "voices.json")
        
        if not os.path.exists(self.voices_dir):
            os.makedirs(self.voices_dir)
            
        self.voices: Dict[str, dict] = {}
        self.load_voices()

    def load_voices(self):
        """Load voices from the metadata file."""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, "r", encoding="utf-8") as f:
                    self.voices = json.load(f)
                logger.info(f"Loaded {len(self.voices)} voices from library.")
            except Exception as e:
                logger.error(f"Failed to load voices metadata: {e}")
                self.voices = {}
        else:
            # Default empty library
            self.voices = {}
            self._save_metadata()

    def _save_metadata(self):
        """Save current voices to the metadata file."""
        try:
            with open(self.metadata_file, "w", encoding="utf-8") as f:
                json.dump(self.voices, f, indent=4, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save voices metadata: {e}")

    def add_voice(self, voice_id: str, name: str, ref_audio_src: str, prompt_text: str = "") -> bool:
        """
        Add a new voice to the library. 
        Copies the reference audio to the library directory.
        """
        if voice_id in self.voices:
            logger.warning(f"Voice ID {voice_id} already exists. Overwriting.")
            
        # Copy audio file to library
        ext = os.path.splitext(ref_audio_src)[1]
        dest_filename = f"{voice_id}{ext}"
        dest_path = os.path.join(self.voices_dir, dest_filename)
        
        try:
            if os.path.abspath(ref_audio_src) != os.path.abspath(dest_path):
                shutil.copy2(ref_audio_src, dest_path)
            
            self.voices[voice_id] = {
                "id": voice_id,
                "name": name,
                "ref_audio_path": dest_path,
                "prompt_text": prompt_text
            }
            self._save_metadata()
            return True
        except Exception as e:
            logger.error(f"Failed to add voice {name}: {e}")
            return False

    def delete_voice(self, voice_id: str) -> bool:
        """Remove a voice and its associated audio file."""
        if voice_id not in self.voices:
            return False
            
        try:
            audio_path = self.voices[voice_id].get("ref_audio_path")
            if audio_path and os.path.exists(audio_path):
                os.remove(audio_path)
            
            del self.voices[voice_id]
            self._save_metadata()
            return True
        except Exception as e:
            logger.error(f"Failed to delete voice {voice_id}: {e}")
            return False

    def rename_voice(self, voice_id: str, new_name: str) -> bool:
        """Update the display name of a voice."""
        if voice_id not in self.voices:
            return False
        
        self.voices[voice_id]["name"] = new_name
        self._save_metadata()
        return True

    def get_all_voices(self) -> List[dict]:
        """Return a list of all voices."""
        return list(self.voices.values())

    def get_voice(self, voice_id: str) -> Optional[dict]:
        """Get details for a specific voice."""
        return self.voices.get(voice_id)
