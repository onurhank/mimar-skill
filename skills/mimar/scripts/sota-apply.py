#!/usr/bin/env python3
import hashlib, json, os, py_compile, re, subprocess, sys, time

FENCE = chr(96) * 3
ENV = os.environ.copy()
ENV["LC_CTYPE"] = "UTF-8"

cwd = os.path.realpath(os.getcwd())
cwd_hash = hashlib.md5(cwd.encode("utf-8")).hexdigest()[:12]
BACKUP_DIR = "/tmp/mimar_backups"
BACKUP_FILE = os.path.join(BACKUP_DIR, f"{cwd_hash}.json")

def safe_path(rel):
    rel = rel.strip().strip(chr(96)).strip('"').strip("'")
    full = os.path.realpath(os.path.join(cwd, rel))
    if not (full == cwd or full.startswith(cwd + os.sep)):
        raise ValueError(f"Guvenlik hatasi: {rel} proje klasoru disinda")
    return full, rel

def run_undo():
    if not os.path.exists(BACKUP_FILE):
        print("❌ Bu klasor icin geri alinacak bir Mimar yedegi bulunamadi.")
        sys.exit(1)
    with open(BACKUP_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    restored, removed = [], []
    for rel, old_content in data.get("existed", {}).items():
        full, _ = safe_path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as wf:
            wf.write(old_content)
        restored.append(rel)
    for rel in data.get("created", []):
        full, _ = safe_path(rel)
        if os.path.exists(full):
            os.remove(full)
            removed.append(rel)
    os.remove(BACKUP_FILE)
    print(f"⏪ Geri alindi (Undo) — Eski haline donen: {restored or 'yok'} | Silinen yeni dosya: {removed or 'yok'}")
    sys.exit(0)

if "--undo" in sys.argv:
    run_undo()

if "--stdin" in sys.argv:
    text = sys.stdin.read()
else:
    text = subprocess.check_output(["pbpaste"], env=ENV).decode("utf-8", errors="replace")

if not text.strip():
    print("❌ Veri bos.")
    sys.exit(1)

with open("AI_PLAN.md", "w", encoding="utf-8") as f:
    f.write(text)

def strip_outer_fence(s):
    lines = s.splitlines(keepends=True)
    if len(lines) >= 2 and lines[0].strip().startswith(FENCE) and lines[-1].strip() == FENCE:
        return "".join(lines[1:-1])
    return s

existed_backup = {}
created_backup = []
applied = 0
failed = []
touched_py = []

def record_backup_before_write(full, rel):
    if rel in existed_backup or rel in created_backup:
        return
    if os.path.exists(full):
        with open(full, "r", encoding="utf-8", errors="replace") as rf:
            existed_backup[rel] = rf.read()
    else:
        created_backup.append(rel)

for m in re.finditer(r"<<<NEW_FILE:\s*(.+?)>>>\r?\n(.*?)<<<END>>>", text, re.DOTALL):
    path_str, body = m.group(1), strip_outer_fence(m.group(2))
    try:
        full, rel = safe_path(path_str)
        record_backup_before_write(full, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as wf:
            wf.write(body)
        print(f"✅ Olusturuldu: {rel}")
        applied += 1
        if full.endswith(".py"):
            touched_py.append((full, rel))
    except Exception as e:
        failed.append(f"{path_str}: {e}")

for m in re.finditer(r"<<<FILE:\s*(.+?)>>>\r?\n(.*?)<<<END>>>", text, re.DOTALL):
    path_str, block_body = m.group(1), m.group(2)
    try:
        full, rel = safe_path(path_str)
        if not os.path.exists(full):
            failed.append(f"{rel} bulunamadi")
            continue
        with open(full, "r", encoding="utf-8") as rf:
            content = rf.read()
        sr_matches = list(re.finditer(
            r"<<<<<<< SEARCH\r?\n(.*?)=======\r?\n(.*?)>>>>>>> REPLACE",
            block_body, re.DOTALL
        ))
        if not sr_matches:
            failed.append(f"{rel}: SEARCH/REPLACE blogu bulunamadi")
            continue
        ok_count = 0
        new_content = content
        for sr in sr_matches:
            search_txt, replace_txt = sr.group(1), sr.group(2)
            exact_cnt = new_content.count(search_txt)
            trimmed_s = search_txt.rstrip("\r\n")
            trimmed_cnt = new_content.count(trimmed_s) if trimmed_s else 0

            if exact_cnt == 1:
                new_content = new_content.replace(search_txt, replace_txt, 1)
                ok_count += 1
            elif exact_cnt > 1:
                failed.append(f"{rel}: SEARCH blogu {exact_cnt} farkli yerde geciyor (belirsiz eslesme engellendi)")
            elif trimmed_cnt == 1:
                new_content = new_content.replace(trimmed_s, replace_txt.rstrip("\r\n"), 1)
                ok_count += 1
            elif trimmed_cnt > 1:
                failed.append(f"{rel}: SEARCH blogu {trimmed_cnt} farkli yerde geciyor (belirsiz eslesme engellendi)")
            else:
                s_lines = [l.rstrip() for l in trimmed_s.splitlines()]
                c_lines = new_content.splitlines()
                c_stripped = [l.rstrip() for l in c_lines]
                hits = [i for i in range(len(c_stripped) - len(s_lines) + 1) if s_lines and c_stripped[i:i+len(s_lines)] == s_lines]
                if len(hits) == 1:
                    idx = hits[0]
                    r_lines = replace_txt.rstrip("\r\n").splitlines()
                    c_lines[idx:idx+len(s_lines)] = r_lines
                    new_content = "\n".join(c_lines) + ("\n" if new_content.endswith("\n") else "")
                    ok_count += 1
                elif len(hits) > 1:
                    failed.append(f"{rel}: SEARCH blogu {len(hits)} farkli yerde geciyor (belirsiz eslesme engellendi)")
                else:
                    failed.append(f"{rel}: SEARCH blogu dosyayla eslesmedi")

        if ok_count > 0:
            record_backup_before_write(full, rel)
            with open(full, "w", encoding="utf-8") as wf:
                wf.write(new_content)
            print(f"✅ Guncellendi: {rel} ({ok_count} degisiklik)")
            applied += ok_count
            if full.endswith(".py"):
                touched_py.append((full, rel))
    except Exception as e:
        failed.append(f"{path_str}: {e}")

if existed_backup or created_backup:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    with open(BACKUP_FILE, "w", encoding="utf-8") as bf:
        json.dump({"timestamp": time.time(), "cwd": cwd, "existed": existed_backup, "created": created_backup}, bf)

syntax_errors = []
for full, rel in touched_py:
    try:
        py_compile.compile(full, doraise=True)
    except py_compile.PyCompileError as pe:
        syntax_errors.append(f"{rel}: {pe.msg}")

if syntax_errors:
    print("\n⚠️ PYTHON SYNTAX HATASI TESPIT EDILDI:")
    for se in syntax_errors:
        print(f"  - {se}")
    sys.exit(2)

if applied == 0 and not failed:
    print("ℹ️ Cevap AI_PLAN.md dosyasina kaydedildi (dogrudan dosya yamasi yok).")
elif failed:
    print("\n⚠️ Bazi bloklar uygulanamadi (AI_PLAN.md guncel, geri almak icin --undo):")
    for err in failed:
        print(f"  - {err}")
    sys.exit(1)
else:
    print(f"🚀 Tamamlandi. {applied} SOTA degisikligi SIFIR ajan tokeni ile yazildi (Geri almak icin: mimar --undo).")
