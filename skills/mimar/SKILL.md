---
name: mimar
description: Kod uretimi, mimari planlama, SOTA code review/bug avciligi ve karmasik hata cozumlerini yerel haftalik ajan kotasini harcamadan macOS Chrome uzerindeki AI Studio (Gemini 4 Carbon), Gemini Ultra (Deep Think) veya ChatGPT Plus sekmelerine devreder. Kullanici "/mimar", "mimar:" dediginde veya bu yetenegi istediginde kullan.
---
# Mimar v2.0 — Akilli macOS Web SOTA Orchestrator

Bu yetenek cagrildiginda sen **Yerel Akilli Yonlendirici (Router) ve Test Dogrulayici** rolundesin. Dosyalarin icini okuyup kendi haftalik kotani harcamadan gorevi en dogru bayraklarla `sota-ask.py` uzerinden Web SOTA beynine devredersin.

## 1. Ajan Karar Matrisi (Hangi Bayragi Secmelisin?)

Gorevi calistirmadan once kullanicinin niyetine gore bayraklara SEN karar ver:

- **Hedef SOTA Beyin Secimi:**
  - Varsayilan (bayraksiz): AI Studio `MIMAR_DEEP` sekmesi (Gemini 4 Carbon + High Thinking). Agir kodlama ve mimari icin standart secim.
  - `--fast`: Basit/rutin ama cok dosyali hizli isler icin AI Studio `MIMAR_FAST` sekmesi.
  - `-g` (`--deep`): Agir matematik, istatistik, bilimsel algoritma kurgusu veya kullanici "Gemini Web / Deep Think" istediginde (`gemini.google.com`).
  - `-c` (`--gpt`): "Ikinci gorus / hakem / ChatGPT" istendiginde veya mevcut model bir bug'da takildiginda (`chatgpt.com`).

- **Calisma Modu Secimi:**
  - Varsayilan (bayraksiz): Kod yamasi uretir ve dosyalari otomatik gunceller.
  - `--review`: Kullanici "incele, bug var mi bak, denetle, review yap" dediginde. Dosyalari degistirmez, SOTA denetim raporunu basar (`AI_REVIEW.md`).
  - `--plan`: Kullanici "once sadece mimari plan cikar, kod yazma" dediginde (`AI_PLAN.md`).
  - `--undo`: Kullanici "son degisikligi geri al / begenmedim" dediginde aninda yedekten doner.

- **Akilli Kapsam Secimi (`-i` / `--changed`):**
  - Dosyalarin ICINI OKUMADAN once sadece klasor agacina (`git status --short` veya `find . -maxdepth 2 -not -path '*/.*'`) hizlica bak (~100 token).
  - Eger projede 15'ten fazla dosya varsa ve gorev belirli modullerle ilgiliyse `-i "src/modul/**,tests/test_modul.py"` vererek SOTA modelin dikkatini odakla (ozellikle `-g` ve `-c` hedeflerinde mutlaka `-i` veya `--changed` ile odaklanmis dosya gonder).

- **Oturum Yonetimi:**
  - Normalde `-f` veya `--new` VERME; `sota-ask.py` icindeki **Auto-Session + Delta Sync** motoru ayni projedeki devam sorularini ve yerelde degisen dosyalari otomatik senkronize eder, 6 tur dolunca veya proje degisince kendisi yeni sekme acar.
  - Sadece tamamen alakasiz yepyeni bir konuya gecildiginde temiz sayfa zorlamak icin `--new` ekle.

## 2. Calistirma ve Otomatik Tamir Protokolu

1. **Komutu Calistir (Timeout >= 360s):**

       python3 <BU_SKILL_KLASORU>/scripts/sota-ask.py [SECILEN_BAYRAKLAR] "<kullanicinin tam istegi>"

2. **Test ve Otomatik Tamir:**
   - Kod modunda dosyalar guncellendikten sonra (veya syntax hatasi kodu `2` donerse) ilgili testleri (`pytest`, `python3 -m unittest`, `npm test` vb.) calistir.
   - Test kirilirsa dosyalari kendin okumak yerine hata ciktisini ayni oturuma geri gonder (`Auto-Session` zaten ayni sekmede Delta Sync ile devam edecektir):

       python3 <BU_SKILL_KLASORU>/scripts/sota-ask.py "Test su hatayi verdi, duzelt: <kisa hata ciktisi>"

3. **Raporlama:**
   Islem bitince hangi SOTA hedefinin kullanildigini, degisen dosyalari (veya `--review` bulgularini) kisa ve net ozetle.
