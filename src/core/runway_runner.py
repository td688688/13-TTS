import os
import json
import logging
import uuid
from datetime import datetime
from typing import Dict, List, Any

logger = logging.getLogger(__name__)

class RunwayRunner:
    def __init__(self, root_dir: str):
        self.root_dir = root_dir
        self.runs_dir = os.path.join(root_dir, 'runs')
        os.makedirs(self.runs_dir, exist_ok=True)
        
        self.suites = {
            "Suite A": {
                "name": "基础闭环验收",
                "description": "验证文本分割、TTS生成、有界队列与播放的基本功能流程。",
                "tasks": [
                    {"text": "你好，这是一条基础闭环测试文本。系统应该能正常分割并生成音频。", "expected": "success"},
                    {"text": "测试短句播放。", "expected": "success"}
                ]
            },
            "Suite B": {
                "name": "性能极限压力",
                "description": "验证长文本流式生成下的 RTF 表现与系统稳定性。",
                "tasks": [
                    {"text": "这是一段非常长的测试文本。" * 20, "expected": "success"}
                ]
            },
            "Suite C": {
                "name": "并发与背压控制",
                "description": "验证在高水位下生成侧是否正确触发背压信号。",
                "tasks": [
                    {"text": "测试背压机制，持续输入大量短句以填满队列。" * 10, "expected": "backpressure_triggered"}
                ]
            },
            "Suite D": {
                "name": "异常与模式切换",
                "description": "模拟 GPU 异常或低性能，验证是否能一键切预生成兜底。",
                "tasks": [
                    {"text": "模拟低性能场景，触发模式建议切换。", "expected": "mode_switch_suggested"}
                ]
            }
        }
        self.current_run = None

    def create_run(self, suite_id: str) -> str:
        if suite_id not in self.suites:
            raise ValueError(f"Unknown suite: {suite_id}")
            
        run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{suite_id.replace(' ', '_')}"
        run_path = os.path.join(self.runs_dir, run_id)
        os.makedirs(run_path, exist_ok=True)
        
        self.current_run = {
            "run_id": run_id,
            "suite_id": suite_id,
            "suite_name": self.suites[suite_id]["name"],
            "start_time": datetime.now().isoformat(),
            "path": run_path,
            "events": [],
            "metrics": []
        }
        
        self.log_event("RUN_START", f"Started {suite_id}")
        self._save_run_meta()
        return run_id

    def log_event(self, event_type: str, message: str, data: Any = None):
        if not self.current_run:
            return
            
        event = {
            "timestamp": datetime.now().isoformat(),
            "type": event_type,
            "message": message,
            "data": data
        }
        self.current_run["events"].append(event)
        
        # Write to events.log in the run dir
        log_file = os.path.join(self.current_run["path"], "events.log")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"[{event['timestamp']}] {event_type}: {message}\n")
            
        self._save_run_meta()

    def log_metric(self, metric_name: str, value: Any):
        if not self.current_run:
            return
            
        metric = {
            "timestamp": datetime.now().isoformat(),
            "name": metric_name,
            "value": value
        }
        self.current_run["metrics"].append(metric)
        self._save_run_meta()

    def _save_run_meta(self):
        if not self.current_run:
            return
        meta_file = os.path.join(self.current_run["path"], "run_meta.json")
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(self.current_run, f, indent=4, ensure_ascii=False)

    def finish_run(self, status: str = "completed"):
        if not self.current_run:
            return
        self.current_run["end_time"] = datetime.now().isoformat()
        self.current_run["status"] = status
        self.log_event("RUN_FINISH", f"Run finished with status: {status}")
        self._save_run_meta()
        
    def get_suites(self):
        return self.suites
