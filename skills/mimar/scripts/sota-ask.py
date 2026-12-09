#!/usr/bin/env python3
import argparse, fnmatch, glob, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import PurePosixPath

FENCE = chr(96) * 3
MARKER = "<<<SOTA_" + "DONE>>>"
SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
STATE_DIR = "/tmp/mimar_sessions"
ENV = os.environ.copy()
ENV["LC_CTYPE"] = "UTF-8"
nvm_bins = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin")), reverse=True)
extra_paths = nvm_bins + ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin")]
ENV["PATH"] = ":".join(extra_paths) + ":" + ENV.get("PATH", "")

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".cache", "data", "work"}
SKIP_FILES = {"AI_PLAN.md", "AI_REVIEW.md", "HANDOFF.md"}
SKIP_EXTS = {".log", ".csv", ".tsv", ".nii", ".gz", ".mgz", ".dcm", ".pyc", ".png", ".jpg", ".jpeg", ".pdf", ".zip", ".tar", ".db", ".sqlite"}

ROLES = {
    "deep":   {"tag": "MIMAR_DEEP",   "badge": "🤖 [MIMAR-CARBON] ", "domain": "aistudio.google.com", "url": "https://aistudio.google.com/prompts/new_chat?model=gemini-4-carbon",   "model_slug": "gemini-4-carbon",   "cmd_enter": True},
    "neon":   {"tag": "MIMAR_NEON",   "badge": "💠 [MIMAR-NEON] ",   "domain": "aistudio.google.com", "url": "https://aistudio.google.com/prompts/new_chat?model=gemini-4-neon",     "model_slug": "gemini-4-neon",     "cmd_enter": True},
    "fast":   {"tag": "MIMAR_FAST",   "badge": "⚡ [MIMAR-FAST] ",   "domain": "aistudio.google.com", "url": "https://aistudio.google.com/prompts/new_chat?model=gemini-4-hydrogen", "model_slug": "gemini-4-hydrogen", "cmd_enter": True},
    "gemini": {"tag": "MIMAR_GEMINI", "badge": "🧠 [MIMAR-GEMINI] ", "domain": "gemini.google.com",   "url": "https://gemini.google.com/app",                                        "model_slug": "",                  "cmd_enter": False},
    "gpt":    {"tag": "MIMAR_GPT",    "badge": "⚖️ [MIMAR-GPT] ",    "domain": "chatgpt.com",         "url": "https://chatgpt.com/",                                                 "model_slug": "",                  "cmd_enter": False},
}

PREFLIGHT_JS = """
(function() {
  try {
    for (const dlg of document.querySelectorAll('mat-dialog-container, [role="dialog"]')) {
      const dt = (dlg.textContent || '');
      if (dt.includes('Link a paid API key') || dt.includes('Save Paid API Key')) {
        const btns = [...dlg.querySelectorAll('button')];
        const closeBtn = dlg.querySelector('button[aria-label*="Close" i], button[aria-label*="Kapat" i], button.close-button')
          || btns.find(b => !(b.textContent || '').includes('Select key') && !(b.textContent || '').includes('Change'));
        if (closeBtn) closeBtn.click();
        document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
      }
    }
    for (const el of document.querySelectorAll('button, [mattooltip], [aria-label], ms-api-key-button')) {
      const info = ((el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('mattooltip') || '') + ' ' + (el.textContent || '')).toLowerCase();
      if (info.includes('unlink api key') || info.includes('unlink paid') || info.includes('paid api key linked') || info.includes('using paid api key')) {
        return 'PAID_LINKED';
      }
    }
  } catch (e) {}
  return 'SUBSCRIPTION_OK';
})()
"""

FOCUS_JS = """
(function() {
  const els = [
    ...document.querySelectorAll('#prompt-textarea, ms-prompt-input-wrapper textarea, ms-autosize-textarea textarea, textarea'),
    ...document.querySelectorAll('rich-textarea [contenteditable="true"], .ql-editor[contenteditable="true"], [contenteditable="true"]')
  ].filter(el => { const r = el.getBoundingClientRect(); return r.width > 80 && r.height > 12; });
  if (!els.length) return 'NO_INPUT';
  const el = els[els.length - 1];
  el.scrollIntoView({block: 'center'});
  el.click();
  el.focus();
  return 'FOCUSED';
})()
"""

POLL_STATUS_JS = """
(function() {
  let generating = false;
  let quotaErrs = 0;
  try {
    for (const b of document.querySelectorAll('button')) {
      const label = ((b.textContent || '') + ' ' + (b.getAttribute('aria-label') || '') + ' ' + (b.getAttribute('mattooltip') || '')).toLowerCase();
      if ((label.includes('stop') || label.includes('cancel') || label.includes('durdur') || label.includes('abbrechen')) && b.offsetWidth > 0 && !b.disabled) {
        generating = true;
        break;
      }
    }
    for (const q of document.querySelectorAll('.quota-exceeded-container, mat-snack-bar-container, [role="alert"], .error-container, .model-error')) {
      const qt = (q.textContent || '').toLowerCase();
      if (qt.includes('reached your rate limit') || qt.includes('quota exceeded') || qt.includes('daily limit') || qt.includes('link an api key to access higher') || qt.includes('link a paid api key')) {
        quotaErrs += 1;
      }
    }
    const scrollers = document.querySelectorAll('.virtual-scroll-container, cdk-virtual-scroll-viewport, ms-autoscroll-container, main');
    for (const s of scrollers) {
      if (s.scrollHeight > s.clientHeight) {
        s.scrollTop = s.scrollHeight;
        s.dispatchEvent(new Event('scroll'));
      }
    }
    for (const d of document.querySelectorAll('div')) {
      if (d.scrollHeight > d.clientHeight + 200) {
        const oy = getComputedStyle(d).overflowY;
        if (oy === 'auto' || oy === 'scroll') {
          d.scrollTop = d.scrollHeight;
        }
      }
    }
    const turns = document.querySelectorAll('.turn-content, ms-chat-turn, [data-message-author-role]');
    if (turns.length) {
      turns[turns.length - 1].scrollIntoView({block: 'end'});
    }
    window.scrollTo(0, document.body.scrollHeight);
  } catch (e) {}

  const m = '<<<SOTA_' + 'DONE>>>';
  const blocks = [];
  for (const el of document.querySelectorAll('pre, code')) {
    const t = (el.textContent || '').trim();
    if (t.includes(m) && !t.includes('COK ONEMLI BITIS SINYALI')) {
      blocks.push(t);
    }
  }
  return JSON.stringify({generating: generating, blocks: blocks, quota_errs: quotaErrs});
})()
"""

def matches_include(rel, include_csv):
    if not include_csv:
        return True
    p = PurePosixPath(rel)
    for raw_pat in include_csv.split(","):
        pat = raw_pat.strip()
        if not pat:
            continue
        if p.match(pat) or fnmatch.fnmatch(rel, pat) or rel == pat or rel.startswith(pat.rstrip("/") + "/"):
            return True
        if "**/" in pat and p.match(pat.replace("**/", "")):
            return True
    return False

def scan_workspace(cwd, include_csv=""):
    hashes, contents = {}, {}
    candidates = []
    git_res = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=cwd, capture_output=True, text=True, env=ENV)
    if git_res.returncode == 0:
        candidates = [line.strip() for line in git_res.stdout.splitlines() if line.strip()]
    else:
        for root, dirs, files in os.walk(cwd):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for fn in files:
                full = os.path.join(root, fn)
                candidates.append(os.path.relpath(full, cwd).replace(os.sep, "/"))

    for rel in candidates:
        base = os.path.basename(rel)
        if base in SKIP_FILES or base.startswith("repomix-output.") or any(rel.lower().endswith(ext) for ext in SKIP_EXTS):
            continue
        if any(part in SKIP_DIRS for part in rel.split("/")):
            continue
        if not matches_include(rel, include_csv):
            continue
        full = os.path.join(cwd, rel)
        if not os.path.isfile(full):
            continue
        try:
            if os.path.getsize(full) > 300_000:
                continue
            with open(full, "rb") as bf:
                raw = bf.read()
            if b"\x00" in raw[:4096]:
                continue
            txt = raw.decode("utf-8", errors="replace")
            hashes[rel] = hashlib.sha256(raw).hexdigest()
            contents[rel] = txt
        except Exception:
            continue
    return hashes, contents

def make_check_osa(browser):
    return f'''
on run argv
  set targetDomain to item 1 of argv
  set roleTag to item 2 of argv
  tell application "{browser}"
    repeat with w in windows
      repeat with t in tabs of w
        if URL of t contains targetDomain then
          set wname to execute t javascript "window.name || ''"
          if wname is roleTag then return "FOUND"
        end if
      end repeat
    end repeat
  end tell
  return "NONE"
end run
'''

def make_ensure_osa(browser):
    return f'''
on run argv
  set targetDomain to item 1 of argv
  set startUrl to item 2 of argv
  set roleTag to item 3 of argv
  set badgeTxt to item 4 of argv
  set forceNew to item 5 of argv
  set modelSlug to item 6 of argv
  tell application "{browser}"
    if (count of windows) is 0 then make new window
    if forceNew is "1" then
      repeat with w in windows
        repeat with t in tabs of w
          if URL of t contains targetDomain then
            execute t javascript "if (window.name === '" & roleTag & "') window.name = ''; 'OK';"
          end if
        end repeat
      end repeat
    else
      repeat with w in windows
        repeat with t in tabs of w
          if URL of t contains targetDomain then
            set wname to execute t javascript "window.name || ''"
            if wname is roleTag then return "EXISTING"
          end if
        end repeat
      end repeat
      repeat with w in windows
        repeat with t in tabs of w
          if (URL of t is "https://gemini.google.com/app") or (URL of t is "https://chatgpt.com/") or ((URL of t contains "aistudio.google.com/prompts/new_chat") and (modelSlug is not "" and URL of t contains modelSlug)) then
            if URL of t contains targetDomain then
              set wname to execute t javascript "window.name || ''"
              if wname is "" then
                execute t javascript "window.name = '" & roleTag & "'; document.title = '" & badgeTxt & "' + document.title; 'OK';"
                return "CLAIMED"
              end if
            end if
          end if
        end repeat
      end repeat
    end if
    tell window 1
      make new tab at end of tabs with properties {{URL:startUrl}}
      set active tab index to (count of tabs)
    end tell
    activate
    return "CREATED"
  end tell
end run
'''

def make_role_tab_osa(browser):
    return f'''
on run argv
  set targetDomain to item 1 of argv
  set roleTag to item 2 of argv
  set bringFront to item 3 of argv
  set jsCode to system attribute "SOTA_JS"
  tell application "{browser}"
    repeat with w in windows
      set tabIdx to 0
      repeat with t in tabs of w
        set tabIdx to tabIdx + 1
        if URL of t contains targetDomain then
          set wname to execute t javascript "window.name || ''"
          if wname is roleTag then
            if bringFront is "1" then
              set active tab index of w to tabIdx
              set index of w to 1
              activate
            end if
            if jsCode is "" then return "FOUND"
            return execute t javascript jsCode
          end if
        end if
      end repeat
    end repeat
  end tell
  return "__NO_TAB__"
end run
'''

def make_active_tab_osa(browser):
    return f'''
on run argv
  set targetDomain to item 1 of argv
  set jsCode to system attribute "SOTA_JS"
  tell application "{browser}"
    if (count of windows) is 0 then return "__NO_WIN__"
    set t to active tab of window 1
    if URL of t contains targetDomain then return execute t javascript jsCode
    return "__LOADING__"
  end tell
end run
'''

def osa(script, args=None, js=""):
    e = ENV.copy()
    e["SOTA_JS"] = js
    res = subprocess.run(["osascript", "-e", script] + (args or []), capture_output=True, text=True, env=e)
    if res.returncode != 0:
        err = res.stderr.strip()
        if "Allow JavaScript from Apple Events" in err or "Apple Etkinliklerinden" in err:
            print("❌ Chrome izni kapali: View > Developer > Allow JavaScript from Apple Events acin.")
            sys.exit(1)
        raise RuntimeError(err)
    return res.stdout.strip()

def show_status():
    print("📊 Mimar v2.2 Oturum Durumu (Subscription-Locked):")
    if os.path.isdir(STATE_DIR):
        for fn in sorted(os.listdir(STATE_DIR)):
            if fn.endswith(".json"):
                with open(os.path.join(STATE_DIR, fn), "r", encoding="utf-8") as f:
                    st = json.load(f)
                age_m = int((time.time() - st.get("updated_at", 0)) / 60)
                print(f"  • {st.get('role')}: {st.get('cwd')} | Tur: {st.get('turns')}/6 | ~{st.get('total_chars', 0)//4} token | {age_m} dk once")
    else:
        print("  • Aktif kayitli oturum yok.")
    cwd = os.path.realpath(os.getcwd())
    bfile = os.path.join("/tmp/mimar_backups", hashlib.md5(cwd.encode("utf-8")).hexdigest()[:12] + ".json")
    print(f"  • Bu klasor icin Undo yedegi: {'VAR (mimar --undo hazir)' if os.path.exists(bfile) else 'YOK'}")
    sys.exit(0)

def build_prompt(mode, task_str, payload_section):
    sig_rule = "COK ONEMLI BITIS SINYALI: Yukaridaki kod blogunun EN SON SATIRINA bitisik ve bosluksuz olarak <<<SOTA_ ve hemen ardindan DONE>>> kelimelerini birlestirerek yaz.\n\n"
    if mode == "review":
        return (
            "Sen bas yazilim denetcisi, algoritma ve bilimsel kod hakemisin. DOSYA DEGISIKLIK YAMASI URETME.\n"
            "Ekteki kodlari derinlemesine incele: gizli buglar, edge-case'ler, matematiksel/istatistiksel mantik hatalari, veri sizintisi ve mimari riskleri bul.\n"
            f"Tum inceleme raporunu (dosya:satir referanslari ve cozum onerileriyle) TEK BIR {FENCE}text kod blogu icinde yaz.\n"
            + sig_rule + f"DENETIM ODAK NOKTASI:\n{task_str}\n" + payload_section
        )
    if mode == "plan":
        return (
            "Sen bas sistem mimarisin. Henuz dogrudan SEARCH/REPLACE yamasi URETME; yerel ajanimin adim adim uygulayabilecegi net, eksiksiz bir mimari uygulama plani (dosya yollarina gore) cikar.\n"
            f"Tum mimari plani TEK BIR {FENCE}text kod blogu icinde yaz.\n"
            + sig_rule + f"MIMARI HEDEF:\n{task_str}\n" + payload_section
        )
    return (
        "Sen bas mimar ve kidemli yazilim muhendisisin. Gorevi eksiksiz coz, tembel kisaltma yapma.\n"
        f"CIKTI FORMATI KURALI: Tum dosya degisikliklerini TEK BIR {FENCE}text kod blogu icinde SADECE su yapiyla ver:\n\n"
        f"{FENCE}text\n"
        "<<<FILE: goreceli/dosya/yolu.py>>>\n"
        "<<<<<<< SEARCH\nmevcut satirlar (girintileriyle birebir ayni, benzersiz baglamla)\n=======\nyeni satirlar\n>>>>>>> REPLACE\n"
        "<<<END>>>\n\n"
        "<<<NEW_FILE: goreceli/yeni_dosya.py>>>\nyeni dosyanin tam kodu\n<<<END>>>\n"
        f"{FENCE}\n\n"
        + sig_rule + f"YAPILACAK GOREV:\n{task_str}\n" + payload_section
    )

def strip_marker_and_fence(ans):
    lines = [l for l in ans.splitlines() if MARKER not in l]
    if lines and lines[0].strip().startswith(FENCE):
        lines = lines[1:]
    if lines and lines[-1].strip() == FENCE:
        lines = lines[:-1]
    return "\n".join(lines).strip()

def execute_on_role(role_key, args, mode, cwd, task_str, include_csv, curr_hashes, curr_contents):
    rcfg = ROLES[role_key]
    role_tag, badge, domain, start_url, model_slug = rcfg["tag"], rcfg["badge"], rcfg["domain"], rcfg["url"], rcfg["model_slug"]

    os.makedirs(STATE_DIR, exist_ok=True)
    state_file = os.path.join(STATE_DIR, f"{role_tag}.json")
    state = None
    if os.path.exists(state_file):
        try:
            with open(state_file, "r", encoding="utf-8") as sf:
                state = json.load(sf)
        except Exception:
            state = None

    check_osa = make_check_osa(args.browser)
    tab_exists = (osa(check_osa, [domain, role_tag]) == "FOUND")

    use_new_tab = False
    send_full_repo = True
    delta_payload = ""

    if args.new:
        use_new_tab = True
    elif not tab_exists:
        use_new_tab = False
        send_full_repo = True
    elif args.followup:
        send_full_repo = False
    elif not state or state.get("cwd") != cwd:
        print("🔄 Proje klasoru degisti -> Otomatik temiz SOTA sekmesi aciliyor...")
        use_new_tab = True
    elif state.get("turns", 0) >= 6 or state.get("total_chars", 0) >= 900_000 or (time.time() - state.get("updated_at", 0)) > 14400:
        print("🔄 Oturum tazeleniyor (6 tur / ~250K token doldu) -> Yeni sekme aciliyor...")
        use_new_tab = True
    else:
        prev_hashes = state.get("file_hashes", {})
        changed = [f for f, h in curr_hashes.items() if prev_hashes.get(f) != h]
        deleted = [f for f in prev_hashes if f not in curr_hashes and matches_include(f, include_csv)]
        delta_chars = sum(len(curr_contents[f]) for f in changed)
        if len(changed) > 12 or delta_chars > 150_000:
            print("🔄 Cok sayida dosya degismis -> Temiz sekmede tam paket gonderiliyor...")
            use_new_tab = True
        else:
            send_full_repo = False
            if changed or deleted:
                print(f"⚡ Akilli Oturum (Tur {state.get('turns', 1)+1}/6): Degisen {len(changed)} dosya Delta Sync ile ekleniyor...")
                parts = ["\n=== SON TURDAN BERI YERELDE DEGISEN DOSYALARIN GUNCEL TAM ICERIGI (DELTA SYNC) ==="]
                if deleted:
                    parts.append("Silinen dosyalar: " + ", ".join(deleted))
                for cf in changed:
                    parts.append(f'<file path="{cf}">\n{curr_contents[cf]}\n</file>')
                delta_payload = "\n".join(parts)
            else:
                print(f"⚡ Akilli Oturum (Tur {state.get('turns', 1)+1}/6): Yerel kod senkron, sadece yeni gorev gonderiliyor...")

    if send_full_repo:
        print("📦 Proje paketleniyor (repomix)...")
        rbin = shutil.which("repomix", path=ENV["PATH"])
        base = [rbin] if rbin else ["npx", "--yes", "repomix"]
        cmd = base + ["--stdout", "--quiet", "--ignore", "AI_PLAN.md,AI_REVIEW.md,HANDOFF.md,repomix-output.*,**/*.log"]
        if include_csv:
            cmd += ["--include", include_csv]
        repo_xml = subprocess.check_output(cmd, env=ENV).decode("utf-8", errors="replace")
        payload_section = "\n=== PROJE KOD TABANI ===\n" + repo_xml
    else:
        payload_section = delta_payload

    full_prompt = build_prompt(mode, task_str, payload_section)

    old_clip = subprocess.check_output(["pbpaste"], env=ENV)
    subprocess.run(["pbcopy"], input=full_prompt.encode("utf-8"), env=ENV, check=True)
    front_app = osa('tell application "System Events" to get name of first application process whose frontmost is true')

    ensure_osa = make_ensure_osa(args.browser)
    role_tab_osa = make_role_tab_osa(args.browser)
    active_osa = make_active_tab_osa(args.browser)

    tstate = osa(ensure_osa, [domain, start_url, role_tag, badge, "1" if use_new_tab else "0", model_slug])
    if tstate == "CREATED":
        print(f"🌐 Yeni {badge.strip()} sekmesi acildi ({start_url}), yuklenmesi bekleniyor...")
        stamp_js = f"window.name = '{role_tag}'; document.title = '{badge}' + document.title; 'OK';"
        for _ in range(25):
            time.sleep(1.0)
            osa(active_osa, [domain], PREFLIGHT_JS)
            if osa(active_osa, [domain], FOCUS_JS) == "FOCUSED":
                osa(active_osa, [domain], stamp_js)
                break

    if domain == "aistudio.google.com":
        pf = osa(role_tab_osa, [domain, role_tag, "1"], PREFLIGHT_JS)
        if pf == "PAID_LINKED" and not args.allow_paid:
            subprocess.run(["pbcopy"], input=old_clip, env=ENV)
            print("⛔ HARDCODED KREDI KALKANI: Bu AI Studio sekmesinde Paid API Key bagli gorunuyor.")
            print("   ULTRA Subscription (ucretsiz gunluk kota) modunda kalmak icin AI Studio icinden Paid Key baglantisini kaldirin.")
            print("   (Bilerek krediden harcamak isterseniz --allow-paid bayragi ekleyin).")
            sys.exit(1)

    before_raw = osa(role_tab_osa, [domain, role_tag, "1"], POLL_STATUS_JS)
    before_data = json.loads(before_raw) if before_raw.startswith("{") else {}
    before_set = set(before_data.get("blocks", []))
    before_qerrs = before_data.get("quota_errs", 0)

    time.sleep(0.35)
    if osa(role_tab_osa, [domain, role_tag, "1"], FOCUS_JS) != "FOCUSED":
        subprocess.run(["pbcopy"], input=old_clip, env=ENV)
        print(f"❌ {badge.strip()} sekmesinde mesaj kutusu bulunamadi.")
        sys.exit(1)

    time.sleep(0.25)
    osa('''
    tell application "System Events"
      keystroke "a" using command down
      delay 0.15
      keystroke "v" using command down
    end tell
    ''')
    wait_paste = 1.4 if len(full_prompt) > 25000 else 0.55
    time.sleep(wait_paste)
    osa(role_tab_osa, [domain, role_tag, "1"], FOCUS_JS)
    time.sleep(0.15)
    send_key = 'key code 36 using command down' if rcfg["cmd_enter"] else 'key code 36'
    osa(f'tell application "System Events" to {send_key}')

    time.sleep(0.45)
    subprocess.run(["pbcopy"], input=old_clip, env=ENV)
    if front_app and front_app != args.browser:
        try:
            osa(f'tell application "{front_app}" to activate')
        except Exception:
            pass

    print(f"⏳ Gorev {badge.strip()} ({domain} - Subscription Modu) sekmesine iletildi. Yanit bekleniyor...")
    deadline = time.time() + args.timeout
    start_wait = time.time()
    idle_polls = 0
    last_wake = 0.0
    answer = None

    while time.time() < deadline:
        time.sleep(1.5)
        raw = osa(role_tab_osa, [domain, role_tag, "0"], POLL_STATUS_JS)
        if not raw.startswith("{"):
            continue
        pdata = json.loads(raw)
        is_gen = pdata.get("generating", False)
        blocks = pdata.get("blocks", [])
        qerrs = pdata.get("quota_errs", 0)
        new_blocks = [b for b in blocks if b not in before_set]

        if new_blocks:
            time.sleep(0.6)
            raw2 = osa(role_tab_osa, [domain, role_tag, "0"], POLL_STATUS_JS)
            blocks2 = json.loads(raw2).get("blocks", blocks) if raw2.startswith("{") else blocks
            new_blocks2 = [b for b in blocks2 if b not in before_set]
            answer = (new_blocks2 or new_blocks)[-1]
            break

        if domain == "aistudio.google.com" and qerrs > before_qerrs:
            return "__QUOTA_EXCEEDED__", None, state_file, state, send_full_repo, use_new_tab, len(full_prompt)

        elapsed = time.time() - start_wait
        if is_gen:
            idle_polls = 0
        elif elapsed > 8.0:
            idle_polls += 1
            if idle_polls >= 2 and (time.time() - last_wake) > 20.0:
                last_wake = time.time()
                idle_polls = 0
                cur_front = osa('tell application "System Events" to get name of first application process whose frontmost is true')
                osa(role_tab_osa, [domain, role_tag, "1"], POLL_STATUS_JS)
                time.sleep(0.35)
                raw_wake = osa(role_tab_osa, [domain, role_tag, "1"], POLL_STATUS_JS)
                if cur_front and cur_front != args.browser:
                    try:
                        osa(f'tell application "{cur_front}" to activate')
                    except Exception:
                        pass
                if raw_wake.startswith("{"):
                    wd = json.loads(raw_wake)
                    if domain == "aistudio.google.com" and wd.get("quota_errs", 0) > before_qerrs:
                        return "__QUOTA_EXCEEDED__", None, state_file, state, send_full_repo, use_new_tab, len(full_prompt)
                    wnew = [b for b in wd.get("blocks", []) if b not in before_set]
                    if wnew:
                        answer = wnew[-1]
                        break

    return ("OK" if answer else "TIMEOUT"), answer, state_file, state, send_full_repo, use_new_tab, len(full_prompt)

def main():
    p = argparse.ArgumentParser(description="Mimar v2.2 — Subscription-Locked macOS Web SOTA Orchestrator")
    p.add_argument("--neon", action="store_true", help="AI Studio Gemini 4 Neon sekmesini kullan")
    p.add_argument("--fast", action="store_true", help="AI Studio Gemini 4 Hydrogen sekmesini kullan")
    p.add_argument("-g", "--gemini", "--deep", dest="gemini", action="store_true", help="gemini.google.com (Ultra Deep Think) kullan")
    p.add_argument("-c", "--gpt", dest="gpt", action="store_true", help="chatgpt.com (Hakem / 2. Goz) kullan")
    p.add_argument("--allow-paid", action="store_true", help="AI Studio icinde Paid API Key bagliysa bile harcamaya izin ver")
    p.add_argument("--no-fallback", action="store_true", help="Gunluk kota dolarsa otomatik gemini.google.com gecisini kapat")
    p.add_argument("--review", action="store_true", help="Salt-okunur SOTA bug/mimari denetim raporu uret")
    p.add_argument("--plan", action="store_true", help="Salt-okunur SOTA mimari plan (AI_PLAN.md) uret")
    p.add_argument("--undo", action="store_true", help="Bu klasordeki son Mimar yamasini geri al")
    p.add_argument("--status", action="store_true", help="Aktif SOTA oturumlarini ve Undo durumunu goster")
    p.add_argument("-f", "--followup", action="store_true", help="Ayni sekmede devam etmeye zorla")
    p.add_argument("--new", action="store_true", help="Yeni temiz sekme acmaya zorla")
    p.add_argument("--changed", action="store_true", help="Sadece git uzerinde degismis dosyalari paketle")
    p.add_argument("-i", "--include", default="", help="Sadece belirli dosyalari paketle (orn: src/**/*.py)")
    p.add_argument("-b", "--browser", default=os.environ.get("SOTA_BROWSER", "Google Chrome"))
    p.add_argument("-t", "--timeout", type=int, default=360)
    p.add_argument("task", nargs="*")
    args = p.parse_args()

    if args.undo:
        sys.exit(subprocess.call([sys.executable, os.path.join(SCRIPT_DIR, "sota-apply.py"), "--undo"]))
    if args.status:
        show_status()
    if not args.task:
        p.print_help()
        sys.exit(1)

    role_key = "gpt" if args.gpt else ("gemini" if args.gemini else ("neon" if args.neon else ("fast" if args.fast else "deep")))
    mode = "review" if args.review else ("plan" if args.plan else "code")
    cwd = os.path.realpath(os.getcwd())
    task_str = " ".join(args.task)

    include_csv = args.include
    if args.changed and not include_csv:
        gr = subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=cwd, capture_output=True, text=True, env=ENV)
        ut = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=cwd, capture_output=True, text=True, env=ENV)
        cfiles = [x.strip() for x in (gr.stdout + "\n" + ut.stdout).splitlines() if x.strip()]
        if cfiles:
            include_csv = ",".join(cfiles)

    curr_hashes, curr_contents = scan_workspace(cwd, include_csv)
    status, answer, state_file, state, send_full_repo, use_new_tab, plen = execute_on_role(
        role_key, args, mode, cwd, task_str, include_csv, curr_hashes, curr_contents
    )

    if status == "__QUOTA_EXCEEDED__" and not args.no_fallback:
        print("🔄 AI Studio gunluk ULTRA Subscription kotasi doldu -> Krediye dokunmadan otomatik gemini.google.com (ULTRA Web) sekmesine geciliyor...")
        role_key = "gemini"
        status, answer, state_file, state, send_full_repo, use_new_tab, plen = execute_on_role(
            role_key, args, mode, cwd, task_str, include_csv, curr_hashes, curr_contents
        )

    if status != "OK" or not answer:
        print("⚠️ Sure doldu veya yanit alinamadi.")
        sys.exit(1)

    rc = 0
    if mode in ("review", "plan"):
        clean_out = strip_marker_and_fence(answer)
        out_file = "AI_REVIEW.md" if mode == "review" else "AI_PLAN.md"
        with open(out_file, "w", encoding="utf-8") as wf:
            wf.write(clean_out + "\n")
        print(f"\n📋 SOTA {mode.upper()} RAPORU ({out_file} dosyasina kaydedildi):\n")
        print(clean_out)
        notif_msg = f"SOTA {mode.upper()} tamamlandi ({out_file})"
    else:
        print("⚡ SOTA yamasi geldi, dosyalara uygulaniyor...")
        ap = subprocess.run([sys.executable, os.path.join(SCRIPT_DIR, "sota-apply.py"), "--stdin"], input=answer, text=True, capture_output=True, env=ENV)
        rc = ap.returncode
        out = (ap.stdout + ap.stderr).strip()
        print(out)
        notif_msg = (out.splitlines()[-1] if out else "Tamamlandi").replace('"', "'").replace("\\", "")

    role_tag = ROLES[role_key]["tag"]
    post_hashes, _ = scan_workspace(cwd, include_csv)
    prev_turns = 0 if (send_full_repo and (use_new_tab or not state or state.get("cwd") != cwd)) else (state.get("turns", 0) if state else 0)
    prev_chars = 0 if prev_turns == 0 else (state.get("total_chars", 0) if state else 0)
    merged_hashes = {} if prev_turns == 0 else dict(state.get("file_hashes", {}))
    merged_hashes.update(post_hashes)

    with open(state_file, "w", encoding="utf-8") as sf:
        json.dump({
            "role": role_tag,
            "cwd": cwd,
            "turns": prev_turns + 1,
            "total_chars": prev_chars + plen + len(answer),
            "include": include_csv,
            "file_hashes": merged_hashes,
            "updated_at": time.time(),
        }, sf)

    subprocess.run(["osascript", "-e", f'display notification "{notif_msg}" with title "Mimar v2.2"'], check=False)
    subprocess.run(["afplay", "/System/Library/Sounds/Pop.aiff"], check=False)
    sys.exit(rc)

if __name__ == "__main__":
    main()
