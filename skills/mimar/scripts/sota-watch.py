#!/usr/bin/env python3
import hashlib, os, subprocess, sys, time

env = os.environ.copy()
env["LC_CTYPE"] = "UTF-8"

def get_clip():
    try:
        return subprocess.check_output(["pbpaste"], env=env).decode("utf-8", errors="replace")
    except Exception:
        return ""

last_hash = hashlib.sha256(get_clip().encode("utf-8")).hexdigest()
print(f"👀 sota-watch aktif! Klasor: {os.getcwd()}")
print("👉 AI Studio veya Gemini App'te 'Copy as markdown' dedigin an kodlar otomatik diske yazilacak (Durdurmak icin Ctrl+C).\n")

while True:
    try:
        time.sleep(0.5)
        clip = get_clip()
        if not clip.strip():
            continue
        h = hashlib.sha256(clip.encode("utf-8")).hexdigest()
        if h == last_hash:
            continue
        last_hash = h
        if "CIKTI FORMATI KURALI" in clip or "=== PROJE KOD TABANI ===" in clip:
            continue
        if ("<<<FILE:" in clip and "<<<<<<< SEARCH" in clip) or ("<<<NEW_FILE:" in clip and "<<<END>>>" in clip):
            print("⚡ SOTA yamasi algilandi, otomatik uygulaniyor...")
            res = subprocess.run([os.path.expanduser("~/.local/bin/sota-apply")], capture_output=True, text=True)
            out = (res.stdout + res.stderr).strip()
            print(out + "\n")
            last_line = out.splitlines()[-1] if out else "Dosyalar guncellendi"
            safe_msg = last_line.replace('"', "'").replace("\\", "")
            subprocess.run(["osascript", "-e", f'display notification "{safe_msg}" with title "SOTA Auto-Apply"'], check=False)
            subprocess.run(["afplay", "/System/Library/Sounds/Pop.aiff"], check=False)
    except KeyboardInterrupt:
        print("\n👋 sota-watch durduruldu.")
        sys.exit(0)
