import os
import json
import platform
import psutil
import zipfile
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class DiagnosticCollector:
    def __init__(self, root_dir):
        self.root_dir = root_dir

    def collect_sys_info(self):
        info = {
            "timestamp": datetime.now().isoformat(),
            "os": platform.system(),
            "os_release": platform.release(),
            "os_version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": psutil.cpu_count(logical=True),
            "memory_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
            "python_version": platform.python_version(),
        }
        
        # Try to get torch / CUDA build info for diagnostics
        try:
            import torch
            torch_version = getattr(torch, "__version__", "unknown")
            torch_version_obj = getattr(torch, "version", None)
            torch_cuda_build = getattr(torch_version_obj, "cuda", None) if torch_version_obj is not None else None
            cuda_is_available = bool(getattr(getattr(torch, "cuda", None), "is_available", lambda: False)())

            info["torch"] = {
                "version": torch_version,
                "cuda_build": torch_cuda_build,
                "cuda_available": cuda_is_available,
            }

            if cuda_is_available:
                try:
                    info["gpu"] = {
                        "name": torch.cuda.get_device_name(0),
                        "memory_total_mb": round(torch.cuda.get_device_properties(0).total_memory / (1024**2), 2),
                    }
                except Exception as e:
                    info["gpu"] = f"Available (torch.cuda.is_available=True) but query failed: {str(e)}"
            else:
                if torch_cuda_build is None:
                    info["gpu"] = "Not Available (torch CPU-only build)"
                else:
                    info["gpu"] = "Not Available (torch CUDA build, no device)"
        except ImportError:
            info["gpu"] = "torch not installed"
            info["torch"] = {"installed": False}
        except Exception as e:
            info["gpu"] = f"torch query failed: {str(e)}"
            info["torch"] = {"installed": True, "error": str(e)}
            
        return info

    def create_bundle(self, output_path, self_check_results=None, run_id=None):
        try:
            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # 1. System Info
                sys_info = self.collect_sys_info()
                zipf.writestr('sysinfo.json', json.dumps(sys_info, indent=4, ensure_ascii=False))
                
                # 2. Self Check Results
                if self_check_results:
                    zipf.writestr('self_check.json', json.dumps(self_check_results, indent=4, ensure_ascii=False))
                
                # 3. Runway Data (Specific run or all runs)
                runs_dir = os.path.join(self.root_dir, 'runs')
                if os.path.exists(runs_dir):
                    if run_id:
                        run_path = os.path.join(runs_dir, run_id)
                        if os.path.exists(run_path):
                            for root, _, files in os.walk(run_path):
                                for file in files:
                                    file_path = os.path.join(root, file)
                                    arcname = os.path.join('runs', run_id, os.path.relpath(file_path, run_path))
                                    zipf.write(file_path, arcname)
                    else:
                        # Include last 3 runs if no specific run_id
                        run_dirs = sorted([d for d in os.listdir(runs_dir) if os.path.isdir(os.path.join(runs_dir, d))], reverse=True)[:3]
                        for r_id in run_dirs:
                            run_path = os.path.join(runs_dir, r_id)
                            for root, _, files in os.walk(run_path):
                                for file in files:
                                    file_path = os.path.join(root, file)
                                    arcname = os.path.join('runs', r_id, os.path.relpath(file_path, run_path))
                                    zipf.write(file_path, arcname)

                # 4. Logs
                logs_dir = os.path.join(self.root_dir, 'logs')
                if os.path.exists(logs_dir):
                    for root, _, files in os.walk(logs_dir):
                        for file in files:
                            if file.endswith('.log') or file.endswith('.jsonl'):
                                file_path = os.path.join(root, file)
                                arcname = os.path.join('logs', os.path.relpath(file_path, logs_dir))
                                zipf.write(file_path, arcname)
                
                # 4. Directory structure (summary)
                structure = []
                for root, dirs, files in os.walk(self.root_dir):
                    # Skip heavy or sensitive dirs
                    if any(skip in root for skip in ['cache', 'voices', 'runtime', 'models', '.git', '__pycache__']):
                        continue
                    rel_path = os.path.relpath(root, self.root_dir)
                    structure.append(f"[{rel_path}]")
                    for f in files:
                        structure.append(f"  - {f}")
                zipf.writestr('structure.txt', '\n'.join(structure))
                
            return True, output_path
        except Exception as e:
            logger.error(f"创建诊断包失败: {str(e)}")
            return False, str(e)
