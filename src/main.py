import sys
import os

import logging
import numpy as np
from datetime import datetime
import time
import threading
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
from utils.logger import setup_logging
from utils.self_check import SelfChecker
from utils.diagnostic import DiagnosticCollector
from core.audio_player import AudioPlayer
from core.generator import Generator
from core.text_segmenter import TextSegmenter
from core.task_queue import TaskQueue
from core.mode_controller import ModeController, GenerationMode
from core.cache_manager import CacheManager
from core.runway_runner import RunwayRunner
from core.voice_manager import VoiceManager
from ui.pages.placeholders import CloneDialog
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QInputDialog, QListWidgetItem
from PySide6.QtCore import QThread, Signal, Qt, QTimer

import queue

class GenerationWorker(QThread):
    """
    Worker thread that handles text segmentation and windowed generation.
    Supports backpressure via TaskQueue.
    """
    segment_finished = Signal(object, int, dict)
    window_started = Signal(int, str)
    finished = Signal()
    error = Signal(str)
    suggestion = Signal(str)

    def __init__(
        self,
        generator,
        text,
        task_queue,
        mode_controller,
        cache_manager,
        voice_id=None,
        done_event: threading.Event | None = None,
        write_cache_files: bool = False,
        **kwargs,
    ):
        super().__init__()
        self.generator = generator
        self.text = text
        self.task_queue = task_queue
        self.mode_controller = mode_controller
        self.cache_manager = cache_manager
        self.voice_id = voice_id
        self.done_event = done_event
        self.write_cache_files = write_cache_files
        self.kwargs = kwargs
        self.segmenter = TextSegmenter()
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        worker_logger = logging.getLogger("GenerationWorker")
        try:
            segments_iter = self.segmenter.split(self.text)
            pending_segment = None
            window_index = 0

            while not self._is_cancelled:
                target_chars = int(self.mode_controller.get_window_size())
                window_parts = []
                window_len = 0

                if pending_segment is not None:
                    window_parts.append(pending_segment)
                    window_len = len(pending_segment)
                    pending_segment = None

                while True:
                    try:
                        seg = next(segments_iter)
                    except StopIteration:
                        seg = None

                    if seg is None:
                        break

                    if window_parts and (window_len + len(seg) > target_chars):
                        pending_segment = seg
                        break

                    window_parts.append(seg)
                    window_len += len(seg)

                    if window_len >= target_chars:
                        break

                if not window_parts:
                    break

                if not self.task_queue.wait_for_capacity(timeout=30):
                    worker_logger.warning("GenerationWorker timed out waiting for TaskQueue capacity.")

                window_text = "".join(window_parts)
                window_index += 1
                self.window_started.emit(window_index, window_text)
                worker_logger.info(f"Generating window: {window_text[:30]}...")

                audio, sr, metrics = self.generator.generate(window_text, self.voice_id, **self.kwargs)

                if self._is_cancelled:
                    break

                duration_sec = float(metrics.get("audio_duration_sec") or (len(audio) / sr if sr else 0))

                cache_path = None
                if self.write_cache_files:
                    timestamp = datetime.now().strftime("%H%M%S_%f")
                    filename = f"chunk_{timestamp}.wav"
                    cache_path = self.cache_manager.save_audio(audio, sr, filename)
                    if not cache_path:
                        self.error.emit("缓存配额不足或保存失败，已停止生成以保护磁盘空间。")
                        break

                msg = self.mode_controller.evaluate_performance(metrics)
                if msg:
                    self.suggestion.emit(msg)

                segment = {
                    "audio": audio,
                    "sr": sr,
                    "metrics": metrics,
                    "cache_path": cache_path,
                    "duration_sec": duration_sec,
                }
                self.task_queue.put(segment)
                self.segment_finished.emit(audio, sr, metrics)

            self.finished.emit()
        except Exception as e:
            # Handle force switching on error (e.g. OOM)
            if self.mode_controller.handle_error(e):
                worker_logger.warning(f"Forced mode switch occurred due to error: {e}")
                self.error.emit(f"检测到系统错误（显存不足或驱动异常），已自动切换到预生成兜底模式。请重试。")
            else:
                worker_logger.error(f"GenerationWorker error: {e}")
                self.error.emit(str(e))
        finally:
            if self.done_event is not None:
                self.done_event.set()

class PlaybackWorker(QThread):
    """
    Worker thread that pulls audio from TaskQueue and plays it.
    """
    started_playing = Signal(dict)
    finished = Signal()

    def __init__(self, audio_player, task_queue, cache_manager, done_event: threading.Event | None = None, prefill_sec: float = 0.0):
        super().__init__()
        self.audio_player = audio_player
        self.task_queue = task_queue
        self.cache_manager = cache_manager
        self.done_event = done_event
        self.prefill_sec = float(prefill_sec or 0.0)
        self._is_cancelled = False
        self._is_active = True
        self._started = False

    def stop(self):
        self._is_cancelled = True
        self._is_active = False

    def run(self):
        worker_logger = logging.getLogger("PlaybackWorker")
        while self._is_active:
            try:
                if (not self._started) and (self.prefill_sec > 0):
                    worker_logger.info(f"Waiting for prefill: target={self.prefill_sec:.1f}s")
                    while self._is_active and (not self._is_cancelled):
                        buffered = self.task_queue.buffered_seconds()
                        if buffered >= self.prefill_sec:
                            break
                        if (self.done_event is not None) and self.done_event.is_set() and (not self.task_queue.empty()):
                            break
                        if (self.done_event is not None) and self.done_event.is_set() and self.task_queue.empty():
                            break
                        time.sleep(0.05)
                    worker_logger.info(f"Prefill satisfied: buffered={self.task_queue.buffered_seconds():.1f}s. Starting playback.")
                    self._started = True

                # Use a small timeout to allow checking _is_active
                item = self.task_queue.get(block=True, timeout=0.5)
                if isinstance(item, dict):
                    audio = item.get("audio")
                    sr = item.get("sr")
                    metrics = item.get("metrics") or {}
                    cache_path = item.get("cache_path")
                else:
                    audio, sr, metrics, cache_path = item
                
                if self._is_cancelled:
                    # Even if cancelled, we should clean up the cache for this item
                    self.cache_manager.delete_file(cache_path)
                    break
                
                self.started_playing.emit(metrics)
                try:
                    expected_sec = (len(audio) / sr) if (audio is not None and sr) else 0
                    worker_logger.info(f"Playback segment start: expected={expected_sec:.2f}s @ {sr}Hz")
                except Exception:
                    pass
                self.audio_player.play(audio, sr)
                self.audio_player.wait() # Wait for this segment to finish
                worker_logger.info("Playback segment finished")
                
                # Cleanup cache after playback (Resource Safety)
                self.cache_manager.delete_file(cache_path)
                
            except queue.Empty:
                # If we're not cancelled and queue is empty, we might be waiting for generator
                if (self.done_event is not None) and self.done_event.is_set():
                    break
                continue
            except Exception as e:
                worker_logger.error(f"PlaybackWorker error: {e}")
                break
        
        self.finished.emit()

class RunwayWorker(QThread):
    """
    Worker thread that executes a Runway Suite.
    """
    progress = Signal(str)
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, runner, suite_id, generator, audio_player, task_queue, mode_controller, cache_manager):
        super().__init__()
        self.runner = runner
        self.suite_id = suite_id
        self.generator = generator
        self.audio_player = audio_player
        self.task_queue = task_queue
        self.mode_controller = mode_controller
        self.cache_manager = cache_manager
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        worker_logger = logging.getLogger("RunwayWorker")
        try:
            run_id = self.runner.create_run(self.suite_id)
            suite = self.runner.suites[self.suite_id]
            self.progress.emit(f"开始运行跑道: {self.suite_id}\nID: {run_id}\n")
            
            # Prepare a default reference audio for the base model
            import numpy as np
            import soundfile as sf
            # Use root_dir from runner
            root_dir = self.runner.root_dir
            ref_audio_path = os.path.join(root_dir, "tests", "data", "ref.wav")
            if not os.path.exists(ref_audio_path):
                os.makedirs(os.path.dirname(ref_audio_path), exist_ok=True)
                dummy_ref = np.zeros(24000)
                sf.write(ref_audio_path, dummy_ref, 24000)

            for i, task in enumerate(suite["tasks"]):
                if self._is_cancelled:
                    break
                
                text = task["text"]
                self.progress.emit(f"任务 {i+1}/{len(suite['tasks'])}: {text[:40]}...")
                
                # Simple execution for now: generate and play
                audio, sr, metrics = self.generator.generate(text, ref_audio=ref_audio_path, ref_text="Hello")
                self.runner.log_metric("rtf", metrics["rtf"])
                self.runner.log_event("TASK_EXEC", f"Executed task {i+1}", {"metrics": metrics})
                
                # Mock playing for runway (optional, but good for validation)
                self.audio_player.play(audio, sr)
                self.audio_player.wait()
                
                self.progress.emit(f"  -> 完成. RTF: {metrics['rtf']:.2f}")
                
            self.runner.finish_run()
            self.finished.emit(run_id)
        except Exception as e:
            worker_logger.error(f"RunwayWorker error: {e}")
            self.error.emit(str(e))

def main():
    # 1. Setup logging
    qt_handler = setup_logging()
    logger = logging.getLogger(__name__)
    
    # 2. Start Application
    app = QApplication(sys.argv)
    
    # Apply global dark theme style
    app.setStyleSheet("""
        QMainWindow, QWidget {
            background-color: #121212;
            color: #ffffff;
        }
        QScrollArea {
            border: none;
        }
        QPushButton {
            background-color: #333333;
            border: 1px solid #555555;
            padding: 5px;
            border-radius: 3px;
        }
        QPushButton:hover {
            background-color: #444444;
        }
        QComboBox {
            background-color: #333333;
            border: 1px solid #555555;
            color: white;
            padding: 2px;
        }
    """)
    
    window = MainWindow()
    
    # Connect logger to bottom bar
    qt_handler.log_signal.connect(window.bottom_bar.append_log)
    
    logger.info("应用启动中...")
    logger.info("版本: V3.0.4.2")
    logger.info("模式: 离线")
    
    # 3. Initialize Utilities & Core
    import queue # Need it for PlaybackWorker exception handling
    
    if getattr(sys, 'frozen', False):
        # Bundled app (dist/13-TTS/)
        root_dir = os.path.dirname(sys.executable)
    else:
        # Development mode
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
    checker = SelfChecker(root_dir)
    collector = DiagnosticCollector(root_dir)
    
    audio_player = AudioPlayer()
    task_queue = TaskQueue(high_watermark=3, low_watermark=1)
    mode_controller = ModeController()
    runway_runner = RunwayRunner(root_dir)
    voice_manager = VoiceManager(root_dir)
    cache_dir = os.path.join(root_dir, "cache")
    cache_manager = CacheManager(cache_dir, quota_mb=1024) # Default 1GB
    generator = None
    
    model_path = os.path.join(root_dir, "qwen3-tts", "Qwen3-TTS-12Hz-0.6B-Base")
    
    # Lazy load generator to avoid blocking UI at start
    def init_generator():
        nonlocal generator
        if generator is not None:
            return True
        try:
            logger.info(f"正在加载模型: {model_path}...")
            generator = Generator(model_path)
            logger.info("模型加载完成。")
            return True
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            return False

    # 4. Audio Device Management
    def refresh_devices():
        devices = audio_player.list_output_devices()
        window.settings_page.combo_devices.clear()
        for dev in devices:
            window.settings_page.combo_devices.addItem(dev['name'], dev['index'])
            if dev['default']:
                window.settings_page.combo_devices.setCurrentIndex(window.settings_page.combo_devices.count() - 1)
    
    refresh_devices()

    pending_device_index = None

    def on_device_changed(index):
        nonlocal pending_device_index
        device_index = window.settings_page.combo_devices.currentData()
        
        if audio_player.is_playing:
            pending_device_index = device_index
            logger.info(f"播放中切换设备: {window.settings_page.combo_devices.currentText()}。将在下一段生效。")
            QMessageBox.information(window, "提示", "设备已更改。当前段播放结束后，下一段将从新设备输出。")
        else:
            audio_player.set_device(device_index)
            pending_device_index = None

    window.settings_page.combo_devices.currentIndexChanged.connect(on_device_changed)

    # 5. Mode Management
    def on_mode_changed(index):
        mode_val = window.play_page.combo_mode.currentData()
        mode_controller.set_mode(GenerationMode(mode_val))
    
    window.play_page.combo_mode.currentIndexChanged.connect(on_mode_changed)

    # 6. Playback Logic
    gen_worker = None
    play_worker = None
    playback_done_event = None
    status_timer = None
    playback_has_started = False
    last_window_index = 0
    last_window_preview = ""
    prefill_target_sec = 0.0

    def start_playback():
        nonlocal gen_worker, play_worker, pending_device_index, playback_done_event
        nonlocal status_timer, playback_has_started, last_window_index, last_window_preview, prefill_target_sec
        
        text = window.play_page.text_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(window, "警告", "请输入要播放的文本。")
            return

        if not init_generator():
            QMessageBox.critical(window, "错误", "模型加载失败，无法生成音频。")
            return

        stop_playback() # Ensure clean state

        window.play_page.btn_play.setEnabled(False)
        window.play_page.status_label.setText("生成中：正在准备首段…")
        logger.info("开始流式语音生成与播放流程...")

        # Apply pending device if any
        if pending_device_index is not None:
            audio_player.set_device(pending_device_index)
            pending_device_index = None

        # Prepare generation parameters
        voice_id = window.play_page.combo_voices.currentData()
        
        if voice_id:
            v_info = voice_manager.get_voice(voice_id)
            kwargs = {
                "ref_audio": v_info['ref_audio_path'],
                "ref_text": v_info.get('prompt_text', "")
            }
            logger.info(f"使用音色: {v_info['name']} ({voice_id})")
        else:
            ref_audio_path = os.path.join(root_dir, "tests", "data", "ref.wav")
            import soundfile as sf
            os.makedirs(os.path.dirname(ref_audio_path), exist_ok=True)
            should_regen = False
            if os.path.exists(ref_audio_path):
                try:
                    data, sr0 = sf.read(ref_audio_path, dtype="float32")
                    peak = float(np.max(np.abs(data))) if getattr(data, "size", 0) else 0.0
                    if peak < 1e-4:
                        should_regen = True
                except Exception:
                    should_regen = True
            else:
                should_regen = True

            if should_regen:
                sr = 24000
                dur = 3.0
                n = int(sr * dur)
                t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
                carrier = (
                    np.sin(2 * np.pi * 120.0 * t)
                    + 0.5 * np.sin(2 * np.pi * 240.0 * t)
                    + 0.25 * np.sin(2 * np.pi * 360.0 * t)
                ).astype(np.float32)
                env = (0.55 + 0.45 * np.sin(2 * np.pi * 3.0 * t)).astype(np.float32)
                noise = np.random.normal(0.0, 1.0, size=n).astype(np.float32)
                wav = (0.04 * carrier * env + 0.008 * noise).astype(np.float32)
                fade_len = max(1, int(sr * 0.05))
                fade = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
                wav[:fade_len] *= fade
                wav[-fade_len:] *= fade[::-1]
                sf.write(ref_audio_path, wav, sr)
                logger.warning("默认音色的参考音频为占位文件，已自动生成非静音 ref.wav；建议在音色库添加/选择音色以获得更自然的效果。")

            kwargs = {
                "ref_audio": ref_audio_path,
                "ref_text": "This is a reference voice."
            }
            logger.info("使用默认音色")

        # Reset Queue
        task_queue.clear()

        # Update UI to match current mode controller state (in case it was switched automatically)
        mode_idx = window.play_page.combo_mode.findData(mode_controller.current_mode.value)
        window.play_page.combo_mode.setCurrentIndex(mode_idx)

        # Clear cache before starting new session
        cache_manager.clear_all()

        playback_done_event = threading.Event()

        if mode_controller.current_mode == GenerationMode.REALTIME_PREFER:
            task_queue.configure(high_watermark=8, low_watermark=2, high_watermark_sec=20.0, low_watermark_sec=6.0)
            prefill_sec = 4.0
        else:
            task_queue.configure(high_watermark=24, low_watermark=6, high_watermark_sec=90.0, low_watermark_sec=25.0)
            prefill_sec = 10.0
        prefill_target_sec = prefill_sec
        playback_has_started = False
        last_window_index = 0
        last_window_preview = ""

        if status_timer is not None:
            status_timer.stop()
            status_timer = None

        def update_status():
            if playback_has_started:
                if status_timer is not None:
                    status_timer.stop()
                return

            buffered = task_queue.buffered_seconds()
            mode_str = "实时" if mode_controller.current_mode == GenerationMode.REALTIME_PREFER else "预生成"
            if prefill_target_sec > 0:
                hint = f"预缓冲 {buffered:.1f}/{prefill_target_sec:.1f}s"
            else:
                hint = f"已缓冲 {buffered:.1f}s"

            if last_window_index > 0:
                preview = last_window_preview.replace("\n", " ").strip()
                if len(preview) > 28:
                    preview = preview[:28] + "…"
                window.play_page.status_label.setText(f"生成中({mode_str}) 第{last_window_index}段：{hint} | {preview}")
            else:
                window.play_page.status_label.setText(f"生成中({mode_str})：{hint}")

        status_timer = QTimer()
        status_timer.setInterval(200)
        status_timer.timeout.connect(update_status)
        status_timer.start()

        # Start Workers
        gen_worker = GenerationWorker(
            generator,
            text,
            task_queue,
            mode_controller,
            cache_manager,
            voice_id=voice_id,
            done_event=playback_done_event,
            write_cache_files=False,
            **kwargs,
        )
        def _on_window_started(idx, wtxt):
            nonlocal last_window_index, last_window_preview
            last_window_index = int(idx)
            last_window_preview = str(wtxt)
        gen_worker.window_started.connect(_on_window_started)
        gen_worker.segment_finished.connect(lambda a, s, m: logger.debug(f"Segment generated: {m['rtf']:.2f} RTF"))
        gen_worker.error.connect(on_gen_error)
        gen_worker.suggestion.connect(on_gen_suggestion)
        gen_worker.finished.connect(lambda: logger.info("所有文本已生成完毕。"))
        
        play_worker = PlaybackWorker(audio_player, task_queue, cache_manager, done_event=playback_done_event, prefill_sec=prefill_sec)
        play_worker.started_playing.connect(on_playback_started)
        
        gen_worker.start()
        play_worker.start()

    def on_playback_started(metrics):
        nonlocal playback_has_started, status_timer
        playback_has_started = True
        if status_timer is not None:
            status_timer.stop()
        mode_str = "实时" if mode_controller.current_mode == GenerationMode.REALTIME_PREFER else "预生成"
        window.play_page.status_label.setText(f"正在播放 ({mode_str})... (RTF: {metrics['rtf']:.2f})")

    def on_gen_suggestion(msg):
        reply = QMessageBox.question(window, "建议切换模式", f"{msg}\n\n是否立即切换并重试？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if reply == QMessageBox.Yes:
            window.play_page.combo_mode.setCurrentIndex(1) # Switch to Pregen
            stop_playback()
            start_playback()

    def on_gen_error(err_msg):
        nonlocal status_timer, playback_has_started
        playback_has_started = False
        if status_timer is not None:
            status_timer.stop()
        logger.error(f"生成流程出错: {err_msg}")
        window.play_page.status_label.setText("生成失败")
        window.play_page.btn_play.setEnabled(True)
        QMessageBox.critical(window, "错误", f"音频生成流程失败: {err_msg}")

    def stop_playback():
        nonlocal gen_worker, play_worker, playback_done_event, status_timer, playback_has_started
        playback_has_started = False
        if status_timer is not None:
            status_timer.stop()
        
        if gen_worker and gen_worker.isRunning():
            gen_worker.cancel()
            gen_worker.wait()
        
        if play_worker and play_worker.isRunning():
            play_worker.stop()
            play_worker.wait()
            
        audio_player.stop()
        
        # Cleanup remaining items in queue
        while not task_queue.empty():
            try:
                item = task_queue.get_nowait()
                if isinstance(item, dict):
                    cache_manager.delete_file(item.get("cache_path"))
                elif len(item) > 3:
                    cache_manager.delete_file(item[3])
            except Exception:
                break
        
        task_queue.clear()
        if playback_done_event is not None:
            playback_done_event.set()
        
        window.play_page.status_label.setText("已停止")
        window.play_page.btn_play.setEnabled(True)
        logger.info("用户手动停止播放流程。")

    window.play_page.btn_play.clicked.connect(start_playback)
    window.play_page.btn_stop.clicked.connect(stop_playback)

    # 7. Runway / Acceptance Harness Logic
    runway_worker = None
    last_run_id = None

    def init_runway_ui():
        suites = runway_runner.get_suites()
        window.harness_page.combo_suites.clear()
        for s_id, s_info in suites.items():
            window.harness_page.combo_suites.addItem(s_id)
        
        def update_desc():
            s_id = window.harness_page.combo_suites.currentText()
            if s_id in suites:
                window.harness_page.suite_desc.setText(suites[s_id]["description"])
        
        window.harness_page.combo_suites.currentIndexChanged.connect(update_desc)
        update_desc()

    init_runway_ui()

    def start_runway():
        nonlocal runway_worker, last_run_id
        
        if not init_generator():
            QMessageBox.critical(window, "错误", "模型加载失败，无法运行跑道。")
            return
            
        suite_id = window.harness_page.combo_suites.currentText()
        window.harness_page.btn_run.setEnabled(False)
        window.harness_page.btn_export_run.setEnabled(False)
        window.harness_page.run_status.clear()
        
        runway_worker = RunwayWorker(runway_runner, suite_id, generator, audio_player, task_queue, mode_controller, cache_manager)
        runway_worker.progress.connect(lambda msg: window.harness_page.run_status.append(msg))
        runway_worker.error.connect(on_runway_error)
        runway_worker.finished.connect(on_runway_finished)
        runway_worker.start()

    def on_runway_error(err):
        window.harness_page.run_status.append(f"\n[错误] {err}")
        window.harness_page.btn_run.setEnabled(True)
        QMessageBox.critical(window, "跑道运行失败", err)

    def on_runway_finished(run_id):
        nonlocal last_run_id
        last_run_id = run_id
        window.harness_page.run_status.append(f"\n[完成] 跑道运行结束。\n结果已保存至 runs/{run_id}")
        window.harness_page.btn_run.setEnabled(True)
        window.harness_page.btn_export_run.setEnabled(True)
        logger.info(f"跑道 {run_id} 运行完成。")

    def export_run_diagnostic():
        if not last_run_id:
            return
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"run_acceptance_{last_run_id}.zip"
        file_path, _ = QFileDialog.getSaveFileName(
            window, "导出跑道验收包", os.path.join(root_dir, default_name), "Zip Files (*.zip)"
        )
        
        if file_path:
            logger.info(f"正在生成跑道验收包: {file_path}")
            success, msg = collector.create_bundle(file_path, self_check_results=last_results, run_id=last_run_id)
            if success:
                logger.info("验收包导出成功。")
                QMessageBox.information(window, "成功", f"跑道验收包已导出至:\n{file_path}")
            else:
                logger.error(f"验收包导出失败: {msg}")
                QMessageBox.critical(window, "失败", f"导出失败: {msg}")

    window.harness_page.btn_run.clicked.connect(start_runway)
    window.harness_page.btn_export_run.clicked.connect(export_run_diagnostic)

    # 8. Voice Library Logic
    def refresh_voice_list():
        # Update Library Page
        window.voice_library_page.list_voices.clear()
        voices = voice_manager.get_all_voices()
        for v in voices:
            item = QListWidgetItem(f"{v['name']} ({v['id']})")
            item.setData(Qt.UserRole, v['id'])
            window.voice_library_page.list_voices.addItem(item)
        
        # Update Play Page Selector
        current_voice_id = window.play_page.combo_voices.currentData()
        window.play_page.combo_voices.clear()
        window.play_page.combo_voices.addItem("默认音色", None)
        for v in voices:
            window.play_page.combo_voices.addItem(v['name'], v['id'])
        
        # Restore selection if still exists
        if current_voice_id:
            idx = window.play_page.combo_voices.findData(current_voice_id)
            if idx >= 0:
                window.play_page.combo_voices.setCurrentIndex(idx)

    def start_voice_clone():
        dialog = CloneDialog(window)
        if dialog.exec():
            data = dialog.get_data()
            import uuid
            v_id = f"voice_{uuid.uuid4().hex[:8]}"
            
            if voice_manager.add_voice(v_id, data['name'], data['file_path'], data['prompt']):
                logger.info(f"音色克隆成功: {data['name']} ({v_id})")
                refresh_voice_list()
                QMessageBox.information(window, "成功", f"音色 '{data['name']}' 已添加到音色库。")
            else:
                QMessageBox.critical(window, "错误", "音色克隆失败，请检查文件权限。")

    def rename_selected_voice():
        item = window.voice_library_page.list_voices.currentItem()
        if not item:
            QMessageBox.warning(window, "提示", "请先从列表中选择一个音色。")
            return
        
        v_id = item.data(Qt.UserRole)
        v_info = voice_manager.get_voice(v_id)
        
        new_name, ok = QInputDialog.getText(window, "重命名音色", "输入新名称:", text=v_info['name'])
        if ok and new_name.strip():
            if voice_manager.rename_voice(v_id, new_name.strip()):
                refresh_voice_list()
                logger.info(f"音色重命名成功: {v_id} -> {new_name}")

    def delete_selected_voice():
        item = window.voice_library_page.list_voices.currentItem()
        if not item:
            QMessageBox.warning(window, "提示", "请先从列表中选择一个音色。")
            return
            
        v_id = item.data(Qt.UserRole)
        reply = QMessageBox.question(window, "确认删除", f"确定要删除音色 {item.text()} 吗？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            if voice_manager.delete_voice(v_id):
                refresh_voice_list()
                logger.info(f"音色已删除: {v_id}")

    window.voice_library_page.btn_clone.clicked.connect(start_voice_clone)
    window.voice_library_page.btn_rename.clicked.connect(rename_selected_voice)
    window.voice_library_page.btn_delete.clicked.connect(delete_selected_voice)

    refresh_voice_list()

    # 9. Existing Utilities Connections
    last_results = []

    def run_check():
        nonlocal last_results
        logger.info("执行系统自检...")
        last_results = checker.check_all()
        all_passed = window.show_self_check(last_results)
        if all_passed:
            logger.info("系统自检通过。")
        else:
            logger.warning("系统自检未通过，请检查错误项。")

    def export_diagnostic():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"diagnostic_{timestamp}.zip"
        file_path, _ = QFileDialog.getSaveFileName(
            window, "导出诊断包", os.path.join(root_dir, default_name), "Zip Files (*.zip)"
        )
        
        if file_path:
            logger.info(f"正在生成诊断包: {file_path}")
            success, msg = collector.create_bundle(file_path, self_check_results=last_results)
            if success:
                logger.info("诊断包导出成功。")
                QMessageBox.information(window, "成功", f"诊断包已导出至:\n{file_path}")
            else:
                logger.error(f"诊断包导出失败: {msg}")
                QMessageBox.critical(window, "失败", f"导出失败: {msg}")

    # Connect signals
    window.self_check_page.btn_retry.clicked.connect(run_check)
    window.self_check_page.btn_diagnostic.clicked.connect(export_diagnostic)
    
    # Find settings page and connect its button
    settings_page = window.stacked_widget.widget(3) # Settings index is 3
    if hasattr(settings_page, 'btn_diagnostic'):
        settings_page.btn_diagnostic.clicked.connect(export_diagnostic)
    
    # Initial run
    run_check()
    
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    from datetime import datetime
    main()
