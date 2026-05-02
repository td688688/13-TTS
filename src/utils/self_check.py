import os
import logging
import sys

logger = logging.getLogger(__name__)

class SelfChecker:
    def __init__(self, root_dir):
        self.root_dir = root_dir
        self.results = []

    def check_all(self):
        self.results = []
        self.results.append(self.check_directories())
        self.results.append(self.check_models())
        self.results.append(self.check_audio_devices())
        self.results.append(self.check_gpu())
        return self.results

    def check_gpu(self):
        try:
            import torch
            torch_version = getattr(torch, "__version__", "unknown")
            torch_version_obj = getattr(torch, "version", None)
            torch_cuda_build = getattr(torch_version_obj, "cuda", None) if torch_version_obj is not None else None

            build_summary = f"PyTorch: {torch_version}; CUDA 构建: {torch_cuda_build or '无'}"

            if torch_cuda_build is None:
                return {
                    "id": "gpu",
                    "name": "GPU 加速",
                    "status": "warning",
                    "message": f"{build_summary}；当前为 CPU-only 构建",
                    "suggestion": "请安装/重新打包 CUDA 版 PyTorch 以启用 GPU 加速。"
                }

            if torch.cuda.is_available():
                device_name = torch.cuda.get_device_name(0)
                vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                return {
                    "id": "gpu",
                    "name": "GPU 加速",
                    "status": "pass",
                    "message": f"{build_summary}；检测到 GPU: {device_name} ({vram_gb:.1f}GB VRAM)",
                    "suggestion": ""
                }

            return {
                "id": "gpu",
                "name": "GPU 加速",
                "status": "warning",
                "message": f"{build_summary}；未检测到可用 CUDA 设备 (当前运行于 CPU)",
                "suggestion": "若有英伟达显卡，请安装/更新驱动并确认 CUDA 可用。"
            }
        except ImportError:
            return {
                "id": "gpu",
                "name": "GPU 加速",
                "status": "fail",
                "message": "缺失 PyTorch 库",
                "suggestion": "请运行 pip install torch"
            }
        except Exception as e:
            return {
                "id": "gpu",
                "name": "GPU 加速",
                "status": "fail",
                "message": f"GPU 检测出错: {str(e)}",
                "suggestion": "请检查驱动与 CUDA 环境。"
            }

    def check_directories(self):
        dirs_to_check = ['cache', 'logs', 'voices']
        failed_dirs = []
        for d in dirs_to_check:
            path = os.path.join(self.root_dir, d)
            if not os.path.exists(path):
                try:
                    os.makedirs(path)
                except Exception as e:
                    failed_dirs.append(f"{d} (无法创建: {str(e)})")
                    continue
            
            # Check write permission
            test_file = os.path.join(path, '.write_test')
            try:
                with open(test_file, 'w') as f:
                    f.write('test')
                os.remove(test_file)
            except Exception as e:
                failed_dirs.append(f"{d} (无写权限: {str(e)})")

        if failed_dirs:
            return {
                "id": "dirs",
                "name": "目录权限",
                "status": "fail",
                "message": f"以下目录不可写: {', '.join(failed_dirs)}",
                "suggestion": "请检查应用运行权限或手动创建目录并赋予写权限。"
            }
        return {"id": "dirs", "name": "目录权限", "status": "pass", "message": "关键目录可写", "suggestion": ""}

    def check_models(self):
        """Checks model assets and verifies manifest if present."""
        import json
        
        # 1. Determine models path
        models_path = os.path.join(self.root_dir, 'models')
        # Compatibility with dev environment
        if not os.path.exists(models_path):
            models_path = os.path.join(self.root_dir, 'qwen3-tts')
            if not os.path.exists(models_path):
                models_path = r"d:\13-TTS\qwen3-tts"

        if not os.path.exists(models_path):
            return {
                "id": "models",
                "name": "模型资产",
                "status": "fail",
                "message": "未找到模型目录 (models/ 或 qwen3-tts/)",
                "suggestion": "请确保模型已下载并放置在正确目录下。"
            }

        # 2. Check for manifest.json
        manifest_path = os.path.join(models_path, 'manifest.json')
        if not os.path.exists(manifest_path):
            # If manifest is missing, we only do existence check of directory
            return {"id": "models", "name": "模型资产", "status": "pass", "message": "模型目录已找到 (清单文件缺失，跳过深度校验)", "suggestion": "建议生成 manifest.json 以支持完整性校验。"}

        # 3. Verify Manifest
        try:
            with open(manifest_path, 'r', encoding='utf-8') as f:
                manifest = json.load(f)
            
            missing_files = []
            corrupted_files = []
            
            for file_info in manifest.get('files', []):
                rel_path = file_info['path']
                expected_size = file_info['size']
                
                # Check existence
                full_path = os.path.join(models_path, rel_path)
                if not os.path.exists(full_path):
                    missing_files.append(rel_path)
                    continue
                
                # Check size (fast check)
                actual_size = os.path.getsize(full_path)
                if actual_size != expected_size:
                    corrupted_files.append(rel_path)
            
            if missing_files or corrupted_files:
                err_msg = ""
                if missing_files:
                    err_msg += f"缺失文件: {len(missing_files)} 个; "
                if corrupted_files:
                    err_msg += f"损坏文件: {len(corrupted_files)} 个;"
                
                return {
                    "id": "models",
                    "name": "模型资产",
                    "status": "fail",
                    "message": f"模型完整性校验失败: {err_msg}",
                    "suggestion": "请检查模型文件是否完整，或重新下载模型并更新 manifest.json。"
                }
                
            return {"id": "models", "name": "模型资产", "status": "pass", "message": "模型资产完整 (经清单核对)", "suggestion": ""}
            
        except Exception as e:
            return {
                "id": "models",
                "name": "模型资产",
                "status": "fail",
                "message": f"清单校验过程出错: {str(e)}",
                "suggestion": "请检查 manifest.json 格式是否正确。"
            }

    def check_audio_devices(self):
        try:
            # We use a simple check for now. In implementation, we might use sounddevice or similar
            # For the skeleton, we'll try to import a library that will be used for playback later
            import sounddevice as sd
            devices = sd.query_devices()
            output_devices = [d for d in devices if d['max_output_channels'] > 0]
            
            if not output_devices:
                return {
                    "id": "audio",
                    "name": "音频设备",
                    "status": "fail",
                    "message": "未检测到可用的音频输出设备",
                    "suggestion": "请检查扬声器或耳机是否连接正常。"
                }
            return {"id": "audio", "name": "音频设备", "status": "pass", "message": f"检测到 {len(output_devices)} 个输出设备", "suggestion": ""}
        except ImportError:
            return {
                "id": "audio",
                "name": "音频库",
                "status": "fail",
                "message": "缺失音频驱动库 (sounddevice)",
                "suggestion": "请运行 pip install sounddevice"
            }
        except Exception as e:
            return {
                "id": "audio",
                "name": "音频设备",
                "status": "fail",
                "message": f"音频子系统异常: {str(e)}",
                "suggestion": "请检查系统音频服务是否开启。"
            }
