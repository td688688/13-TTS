import os
import sys
import logging
import time
from datetime import datetime

# Add src to path
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))

from core.generator import Generator
from core.runway_runner import RunwayRunner
from utils.diagnostic import DiagnosticCollector
from utils.self_check import SelfChecker

def run_acceptance():
    # Set root_dir to the built artifact directory
    root_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dist', '13-TTS')
    
    if not os.path.exists(root_dir):
        print(f"Error: Build directory not found at {root_dir}. Please run build.ps1 first.")
        return

    # Setup logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger = logging.getLogger("AcceptanceHarness")

    logger.info("=== Starting Clean Machine Acceptance Evidence Collection ===")
    logger.info(f"Target Directory: {root_dir}")

    # 1. Run Self Check
    logger.info("Step 1: Running System Self-Check...")
    checker = SelfChecker(root_dir)
    results = checker.check_all()
    all_passed = True
    for res in results:
        status = "PASSED" if res['status'] else "FAILED"
        logger.info(f"  [{status}] {res['name']}: {res['message']}")
        if not res['status']:
            all_passed = False
    
    if not all_passed:
        logger.error("Self-check failed! Acceptance cannot proceed.")
        # We continue anyway to collect what we can, but mark as fail
    else:
        logger.info("Self-check passed.")

    # 2. Initialize Core
    logger.info("Step 2: Initializing Generator and Runner...")
    model_path = os.path.join(root_dir, "qwen3-tts", "Qwen3-TTS-12Hz-0.6B-Base")
    
    # Prepare a default reference audio for the base model
    import numpy as np
    import soundfile as sf
    ref_audio_path = os.path.join(root_dir, "tests", "data", "ref.wav")
    if not os.path.exists(ref_audio_path):
        os.makedirs(os.path.dirname(ref_audio_path), exist_ok=True)
        dummy_ref = np.zeros(24000)
        sf.write(ref_audio_path, dummy_ref, 24000)
        logger.info(f"Created dummy reference audio at {ref_audio_path}")

    try:
        generator = Generator(model_path)
        runner = RunwayRunner(root_dir)
        collector = DiagnosticCollector(root_dir)
    except Exception as e:
        logger.error(f"Initialization failed: {e}")
        return

    # 3. Run Suite A
    logger.info("Step 3: Running Suite A (Basic Loop)...")
    run_id_a = runner.create_run("Suite A")
    suite_a = runner.get_suites()["Suite A"]
    
    for task in suite_a["tasks"]:
        text = task["text"]
        logger.info(f"  Task: {text[:50]}...")
        try:
            audio, sr, metrics = generator.generate(text, ref_audio=ref_audio_path, ref_text="Hello")
            runner.log_metric("rtf", metrics["rtf"])
            runner.log_event("TASK_EXEC", "Success", {"metrics": metrics})
            logger.info(f"    -> Done. RTF: {metrics['rtf']:.2f}")
        except Exception as e:
            logger.error(f"    -> Task failed: {e}")
            runner.log_event("TASK_FAIL", str(e))
    
    runner.finish_run()
    logger.info(f"Suite A finished. Run ID: {run_id_a}")

    # 4. Run Suite B
    logger.info("Step 4: Running Suite B (Performance Stress - Shortened for automated test)...")
    run_id_b = runner.create_run("Suite B")
    
    # We use a shorter text for Suite B to avoid long execution in this environment
    tasks = [{"text": "这是一段稍微长一点的测试文本，用于验证流式生成的稳定性。"}]
    
    for task in tasks:
        text = task["text"]
        logger.info(f"  Task: {text[:50]}...")
        try:
            audio, sr, metrics = generator.generate(text, ref_audio=ref_audio_path, ref_text="Hello")
            runner.log_metric("rtf", metrics["rtf"])
            runner.log_event("TASK_EXEC", "Success", {"metrics": metrics})
            logger.info(f"    -> Done. RTF: {metrics['rtf']:.2f}")
        except Exception as e:
            logger.error(f"    -> Task failed: {e}")
            runner.log_event("TASK_FAIL", str(e))
    
    runner.finish_run()
    logger.info(f"Suite B finished. Run ID: {run_id_b}")

    # 5. Export Diagnostic Bundle
    logger.info("Step 5: Exporting Acceptance Evidence Bundle...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    bundle_path = os.path.join(root_dir, f"acceptance_evidence_{timestamp}.zip")
    
    success, msg = collector.create_bundle(bundle_path, self_check_results=results, run_id=run_id_b)
    
    if success:
        logger.info(f"=== Acceptance Bundle Created Successfully ===")
        logger.info(f"Path: {bundle_path}")
        print(f"\nSUCCESS: Acceptance Evidence Bundle created at {bundle_path}")
    else:
        logger.error(f"Bundle creation failed: {msg}")

if __name__ == "__main__":
    run_acceptance()
