#!/usr/bin/env python3
import os, re, subprocess, sys

env = os.environ.copy()
env["LC_CTYPE"] = "UTF-8"
if "--stdin" in sys.argv:
    text = sys.stdin.read()
else:
    text = subprocess.check_output(["pbpaste"], env=env).decode("utf-8", errors="replace")

if not text.strip():
    print("❌ Veri bos!")
    sys.exit(1)

with open("AI_PLAN.md", "w", encoding="utf-8") as f:
    f.write(text)

FENCE = chr(96) * 3
def strip_outer_fence(s):
    lines = s.splitlines(keepends=True)
    if len(lines) >= 2 and lines[0].strip().startswith(FENCE) and lines[-1].strip() == FENCE:
        return "".join(lines[1:-1])
    return s

cwd = os.path.realpath(os.getcwd())
def safe_path(rel):
    rel = rel.strip().strip(chr(96)).strip('"').strip("'")
    full = os.path.realpath(os.path.join(cwd, rel))
    if not (full == cwd or full.startswith(cwd + os.sep)):
        raise ValueError(f"Guvenlik hatasi: {rel} proje klasoru disinda!")
    return full, rel

applied = 0
failed = []

for m in re.finditer(r"<<<NEW_FILE:\s*(.+?)>>>\r?\n(.*?)<<<END>>>", text, re.DOTALL):
    path_str, body = m.group(1), strip_outer_fence(m.group(2))
    try:
        full, rel = safe_path(path_str)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body)
        print(f"✅ Olusturuldu: {rel}")
        applied += 1
    except Exception as e:
        failed.append(f"{path_str}: {e}")

for m in re.finditer(r"<<<FILE:\s*(.+?)>>>\r?\n(.*?)<<<END>>>", text, re.DOTALL):
    path_str, block_body = m.group(1), m.group(2)
    try:
        full, rel = safe_path(path_str)
        if not os.path.exists(full):
            failed.append(f"{rel} bulunamadi")
            continue
        with open(full, "r", encoding="utf-8") as f:
            content = f.read()
        sr_matches = list(re.finditer(
            r"<<<<<<< SEARCH\r?\n(.*?)=======\r?\n(.*?)>>>>>>> REPLACE",
            block_body, re.DOTALL
        ))
        if not sr_matches:
            failed.append(f"{rel}: SEARCH/REPLACE blogu bulunamadi")
            continue
        ok_count = 0
        for sr in sr_matches:
            search_txt, replace_txt = sr.group(1), sr.group(2)
            if search_txt in content:
                content = content.replace(search_txt, replace_txt, 1)
                ok_count += 1
            elif search_txt.rstrip("\r\n") in content:
                content = content.replace(search_txt.rstrip("\r\n"), replace_txt.rstrip("\r\n"), 1)
                ok_count += 1
            else:
                s_lines = [l.rstrip() for l in search_txt.rstrip("\r\n").splitlines()]
                c_lines = content.splitlines()
                c_stripped = [l.rstrip() for l in c_lines]
                matched_idx = next((i for i in range(len(c_stripped) - len(s_lines) + 1) if c_stripped[i:i+len(s_lines)] == s_lines), -1)
                if matched_idx != -1:
                    r_lines = replace_txt.rstrip("\r\n").splitlines()
                    c_lines[matched_idx:matched_idx+len(s_lines)] = r_lines
                    content = "\n".join(c_lines) + ("\n" if content.endswith("\n") else "")
                    ok_count += 1
                else:
                    failed.append(f"{rel}: SEARCH blogu eslesmedi")
        if ok_count > 0:
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"✅ Guncellendi: {rel} ({ok_count} degisiklik)")
            applied += ok_count
    except Exception as e:
        failed.append(f"{path_str}: {e}")

if applied == 0 and not failed:
    print("ℹ️ Cevap AI_PLAN.md dosyasina kaydedildi (dogrudan dosya yamasi yok).")
elif failed:
    print("\n⚠️ Eslesmeyen bloklar var (AI_PLAN.md guncel):")
    for err in failed:
        print(f"  - {err}")
else:
    print(f"🚀 Tamamlandi! {applied} SOTA degisikligi SIFIR ajan tokeni ile dosyalara yazildi!")
