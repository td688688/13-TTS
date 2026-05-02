import os
import json
import hashlib
import argparse

def get_file_hash(filepath):
    """Simple hash for integrity check. Using MD5 for speed as this is not for security."""
    hash_md5 = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def generate_manifest(target_dir, output_file):
    manifest = {
        "files": []
    }
    
    for root, dirs, files in os.walk(target_dir):
        for file in files:
            # Skip the manifest file itself if it already exists
            if file == "manifest.json":
                continue
                
            filepath = os.path.join(root, file)
            rel_path = os.path.relpath(filepath, target_dir)
            size = os.path.getsize(filepath)
            
            print(f"Processing {rel_path}...")
            manifest["files"].append({
                "path": rel_path.replace("\\", "/"),
                "size": size,
                "md5": get_file_hash(filepath)
            })
            
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    
    print(f"\nManifest generated at: {output_file}")
    print(f"Total files recorded: {len(manifest['files'])}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate models manifest for integrity check.")
    parser.get_default("target_dir")
    parser.add_argument("--dir", default="qwen3-tts", help="Directory to scan (default: qwen3-tts)")
    parser.add_argument("--out", default="qwen3-tts/manifest.json", help="Output manifest file")
    
    args = parser.parse_args()
    
    # Ensure target dir exists
    if not os.path.exists(args.dir):
        print(f"Error: Directory {args.dir} not found.")
        exit(1)
        
    generate_manifest(args.dir, args.out)
