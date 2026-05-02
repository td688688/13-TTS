import pkgutil

__path__ = pkgutil.extend_path(__path__, __name__)

from transformers import PretrainedConfig
from transformers.modeling_utils import PreTrainedModel

from .tokenizer_12hz.configuration_qwen3_tts_tokenizer_v2 import Qwen3TTSTokenizerV2Config
from .tokenizer_12hz.modeling_qwen3_tts_tokenizer_v2 import Qwen3TTSTokenizerV2Model


class Qwen3TTSTokenizerV1Config(PretrainedConfig):
    model_type = "qwen3_tts_tokenizer_25hz"


class Qwen3TTSTokenizerV1Model(PreTrainedModel):
    config_class = Qwen3TTSTokenizerV1Config

    def __init__(self, *args, **kwargs):
        super().__init__(self.config_class())
        raise RuntimeError("Qwen3 25Hz Tokenizer 依赖 SoX，当前离线包未包含该依赖")


__all__ = [
    "Qwen3TTSTokenizerV1Config",
    "Qwen3TTSTokenizerV1Model",
    "Qwen3TTSTokenizerV2Config",
    "Qwen3TTSTokenizerV2Model",
]
