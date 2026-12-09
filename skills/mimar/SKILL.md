---
name: mimar
description: Kod uretimi, yeni ozellik, refactoring ve karmasik hata cozumlerini yerel haftalik ajan kotasini harcamadan macOS Chrome uzerindeki AI Studio (Gemini 4 Carbon) veya Gemini Web (Deep Think) sekmesine devreder, dosyalari otomatik yazar ve testleri dogrular. Kullanici "/mimar", "mimar:" dediginde veya bu yetenegi istediginde kullan.
---
# Mimar — macOS Web SOTA Orchestrator Skill

Bu yetenek cagrildiginda sen **Yerel Koordinator ve Test Dogrulayici** rolundesin; kod okuma, mimari tasarim ve kod uretimini Chrome uzerindeki SOTA model (`sota-ask.py`) yapar.

## Calisma Protokolu

1. **Dosya Tarama Yasagi (Kota Koruma):**
   Baslangicta projedeki kod dosyalarini kendi `Read/View` veya `Grep/Search` araclarinla OKUMA.

2. **SOTA Modele Gorev Gonderimi:**
   Bu `SKILL.md` dosyasinin bulundugu klasordeki `scripts/sota-ask.py` betigini `python3` ile calistir (timeout en az 300 saniye):

       python3 <BU_SKILL_KLASORU>/scripts/sota-ask.py "<kullanicinin tam istegi>"

   Bayraklar:
   - Ayni ozellik uzerinde devam sorusu veya hata tamiri (projeyi tekrar yuklemez): `-f`
   - AI Studio yerine Gemini Web (`gemini.google.com`) kullanmak icin: `-g`
   - Yeni temiz bir SOTA sekmesi acmak icin: `--new`
   - Sadece belirli dosyalari paketlemek icin: `-i "src/**/*.py"`

3. **Test ve Otomatik Tamir Dongusu:**
   - Betik dosyalari guncelledikten sonra projedeki test komutunu calistir.
   - Test hata verirse dosyalari kendin okumak yerine hatayi `-f` ile ayni SOTA sekmesine geri gonder:

       python3 <BU_SKILL_KLASORU>/scripts/sota-ask.py -f "Test su hatayi verdi, duzelt: <kisa hata>"

4. **Raporlama:**
   Testler gectiginde sadece degisen dosyalari ve test sonucunu 2 satirda ozetle.
