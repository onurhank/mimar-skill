#!/usr/bin/env python3
import argparse, glob, json, os, shutil, subprocess, sys, time

FENCE = chr(96) * 3
SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
ENV = os.environ.copy()
ENV["LC_CTYPE"] = "UTF-8"
nvm_bins = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin")), reverse=True)
extra_paths = nvm_bins + ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin")]
ENV["PATH"] = ":".join(extra_paths) + ":" + ENV.get("PATH", "")

STAMP_JS = "window.name = 'SOTA_TAB'; if (!document.title.startsWith('🤖')) document.title = '🤖 [SOTA] ' + document.title; 'OK';"

FOCUS_JS = """
(function() {
  const els = [
    ...document.querySelectorAll('ms-prompt-input-wrapper textarea, ms-autosize-textarea textarea, textarea'),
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

GET_BLOCKS_JS = """
(function() {
  const m = '<<<SOTA_' + 'DONE>>>';
  const out = [];
  for (const el of document.querySelectorAll('pre, code')) {
    const t = (el.textContent || '').trim();
    if (t.includes(m) && !t.includes('COK ONEMLI BITIS SINYALI')) {
      out.push(t);
    }
  }
  return JSON.stringify(out);
})()
"""

def make_ensure_osa(browser):
    return f'''
on run argv
  set targetDomain to item 1 of argv
  set startUrl to item 2 of argv
  set forceNew to item 3 of argv
  tell application "{browser}"
    if (count of windows) is 0 then
      make new window
    end if
    if forceNew is "1" then
      repeat with w in windows
        repeat with t in tabs of w
          if URL of t contains targetDomain then
            execute t javascript "if (window.name === 'SOTA_TAB') window.name = ''; 'OK';"
          end if
        end repeat
      end repeat
    else
      repeat with w in windows
        repeat with t in tabs of w
          if URL of t contains targetDomain then
            set tag to execute t javascript "(window.name === 'SOTA_TAB') ? '1' : '0'"
            if tag is "1" then
              return "EXISTING"
            end if
          end if
        end repeat
      end repeat
      repeat with w in windows
        repeat with t in tabs of w
          if (URL of t contains "aistudio.google.com/prompts/new_chat") or (URL of t is "https://gemini.google.com/app") then
            execute t javascript "window.name = 'SOTA_TAB'; if (!document.title.startsWith('🤖')) document.title = '🤖 [SOTA] ' + document.title; 'OK';"
            return "CLAIMED"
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

def make_sota_tab_osa(browser):
    return f'''
on run argv
  set targetDomain to item 1 of argv
  set bringFront to item 2 of argv
  set jsCode to system attribute "SOTA_JS"
  tell application "{browser}"
    repeat with w in windows
      set tabIdx to 0
      repeat with t in tabs of w
        set tabIdx to tabIdx + 1
        if URL of t contains targetDomain then
          set tag to execute t javascript "(window.name === 'SOTA_TAB') ? '1' : '0'"
          if tag is "1" then
            if bringFront is "1" then
              set active tab index of w to tabIdx
              set index of w to 1
              activate
            end if
            if jsCode is "" then
              return "FOUND"
            else
              return execute t javascript jsCode
            end if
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
    if URL of t contains targetDomain then
      return execute t javascript jsCode
    end if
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

def main():
    p = argparse.ArgumentParser()
    p.add_argument("-g", "--gemini", action="store_true", help="gemini.google.com kullan")
    p.add_argument("-f", "--followup", action="store_true", help="Repomix olmadan ayni 🤖 [SOTA] sekmesinde devam et")
    p.add_argument("--new", action="store_true", help="Yeni temiz bir 🤖 [SOTA] sekmesi ac")
    p.add_argument("-i", "--include", default="", help="Belirli dosyalari paketle (orn: src/**/*.py)")
    p.add_argument("-b", "--browser", default=os.environ.get("SOTA_BROWSER", "Google Chrome"))
    p.add_argument("-t", "--timeout", type=int, default=300)
    p.add_argument("task", nargs="+")
    args = p.parse_args()

    domain = "gemini.google.com" if args.gemini else "aistudio.google.com"
    start_url = "https://gemini.google.com/app" if args.gemini else "https://aistudio.google.com/prompts/new_chat"
    task_str = " ".join(args.task)

    header = (
        "Sen bas mimar ve kidemli yazilim muhendisisin. Gorevi eksiksiz coz, tembel kisaltma yapma.\n"
        f"CIKTI FORMATI KURALI: Tum dosya degisikliklerini TEK BIR {FENCE}text kod blogu icinde SADECE su yapiyla ver:\n\n"
        f"{FENCE}text\n"
        "<<<FILE: goreceli/dosya/yolu.py>>>\n"
        "<<<<<<< SEARCH\nmevcut satirlar\n=======\nyeni satirlar\n>>>>>>> REPLACE\n"
        "<<<END>>>\n\n"
        "<<<NEW_FILE: goreceli/yeni_dosya.py>>>\nyeni dosyanin tam kodu\n<<<END>>>\n"
        f"{FENCE}\n\n"
        "COK ONEMLI BITIS SINYALI: Yukaridaki kod blogunun EN SON SATIRINA bitisik ve bosluksuz olarak <<<SOTA_ ve hemen ardindan DONE>>> kelimelerini birlestirerek yaz.\n\n"
        f"YAPILACAK GOREV:\n{task_str}\n"
    )

    if args.followup and not args.new:
        full_prompt = header
    else:
        print("📦 Proje paketleniyor (repomix)...")
        rbin = shutil.which("repomix", path=ENV["PATH"])
        base = [rbin] if rbin else ["npx", "--yes", "repomix"]
        cmd = base + ["--stdout", "--quiet", "--ignore", "AI_PLAN.md,HANDOFF.md,repomix-output.*,**/*.log"]
        if args.include:
            cmd += ["--include", args.include]
        repo_xml = subprocess.check_output(cmd, env=ENV).decode("utf-8", errors="replace")
        full_prompt = header + "\n=== PROJE KOD TABANI ===\n" + repo_xml

    old_clip = subprocess.check_output(["pbpaste"], env=ENV)
    subprocess.run(["pbcopy"], input=full_prompt.encode("utf-8"), env=ENV, check=True)
    front_app = osa('tell application "System Events" to get name of first application process whose frontmost is true')

    ensure_osa = make_ensure_osa(args.browser)
    tab_osa = make_sota_tab_osa(args.browser)
    active_osa = make_active_tab_osa(args.browser)

    state = osa(ensure_osa, [domain, start_url, "1" if args.new else "0"])
    if state == "CREATED":
        print(f"🌐 Yeni ozel 🤖 [SOTA] sekmesi acildi ({domain}), yuklenmesi bekleniyor...")
        for _ in range(25):
            time.sleep(1.0)
            if osa(active_osa, [domain], FOCUS_JS) == "FOCUSED":
                osa(active_osa, [domain], STAMP_JS)
                break

    before_raw = osa(tab_osa, [domain, "1"], GET_BLOCKS_JS)
    before_set = set(json.loads(before_raw)) if before_raw.startswith("[") else set()

    time.sleep(0.35)
    if osa(tab_osa, [domain, "1"], FOCUS_JS) != "FOCUSED":
        subprocess.run(["pbcopy"], input=old_clip, env=ENV)
        print(f"❌ 🤖 [SOTA] sekmesinde mesaj kutusu bulunamadi.")
        sys.exit(1)

    time.sleep(0.25)
    osa('''
    tell application "System Events"
      keystroke "a" using command down
      delay 0.15
      keystroke "v" using command down
    end tell
    ''')
    time.sleep(1.4)
    osa(tab_osa, [domain, "1"], FOCUS_JS)
    time.sleep(0.2)
    send_key = 'key code 36' if args.gemini else 'key code 36 using command down'
    osa(f'tell application "System Events" to {send_key}')

    time.sleep(0.5)
    subprocess.run(["pbcopy"], input=old_clip, env=ENV)
    if front_app and front_app != args.browser:
        try:
            osa(f'tell application "{front_app}" to activate')
        except Exception:
            pass

    print(f"⏳ Istek 🤖 [SOTA] ({domain}) sekmesine gonderildi! Cevap bekleniyor...")
    deadline = time.time() + args.timeout
    answer = None
    while time.time() < deadline:
        time.sleep(1.5)
        raw = osa(tab_osa, [domain, "0"], GET_BLOCKS_JS)
        if not raw.startswith("["):
            continue
        blocks = json.loads(raw)
        new_blocks = [b for b in blocks if b not in before_set]
        if new_blocks:
            time.sleep(0.6)
            raw2 = osa(tab_osa, [domain, "0"], GET_BLOCKS_JS)
            blocks2 = json.loads(raw2) if raw2.startswith("[") else blocks
            new_blocks2 = [b for b in blocks2 if b not in before_set]
            answer = (new_blocks2 or new_blocks)[-1]
            break

    if not answer:
        print("⚠️ Sure doldu (timeout), cevap henuz tamamlanmadi.")
        sys.exit(1)

    print("⚡ SOTA cevabi geldi! Dosyalara uygulaniyor...")
    ap = subprocess.run([os.path.join(SCRIPT_DIR, "sota-apply.py"), "--stdin"], input=answer, text=True, capture_output=True, env=ENV)
    out = (ap.stdout + ap.stderr).strip()
    print(out)
    last_line = (out.splitlines()[-1] if out else "Tamamlandi").replace('"', "'").replace("\\", "")
    subprocess.run(["osascript", "-e", f'display notification "{last_line}" with title "SOTA Carbon Skill"'], check=False)
    subprocess.run(["afplay", "/System/Library/Sounds/Pop.aiff"], check=False)

if __name__ == "__main__":
    main()
