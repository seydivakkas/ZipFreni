# ZipFreni

**Göndermeden önce kontrol et.**

![Tests](https://img.shields.io/github/actions/workflow/status/seydivakkas/ZipFreni/ci.yml?branch=main&label=Tests&style=flat-square)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white&style=flat-square)
![Zero Dependencies](https://img.shields.io/badge/Ba%C4%9F%C4%B1ml%C4%B1l%C4%B1k-S%C4%B1f%C4%B1r%20(Stdlib)-2ea44f?style=flat-square)
![Read-Only](https://img.shields.io/badge/%C3%87al%C4%B1%C5%9Fma-Yerel%20%E2%80%A2%20Salt%20Okunur-0969da?style=flat-square)
![All Rights Reserved](https://img.shields.io/badge/license-All%20Rights%20Reserved-red?style=flat-square)

**ZipFreni**, müşteriye, ekip arkadaşlarına veya üçüncü taraflara gönderilecek **ZIP ve TAR (`.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tar.xz`)** arşivlerinin içindeki dosya adlarını, yollarını ve arşiv üst verilerini (*metadata*) inceleyen **yerel, salt okunur ve sıfır bağımlılıklı** bir teslimat kontrol aracıdır.

Arşiv içindeki hiçbir dosyayı diske çıkarmaz, değiştirmez veya internete göndermez. Yalnızca arşiv dizinindeki kayıt bilgilerini okuyarak unutulmuş `.env`, `.git`, SSH anahtarı, fiyat/müşteri belgesi, düzenlenebilir kaynak çizim veya izin verilmeyen uzantıları saniyeler içinde yakalar.

---

## Tanıtım Demosu

![ZipFreni Arayüz Demosu](assets/demo.gif)

*Yukarıdaki canlı demo, `examples/risky_delivery.zip` arşivinin `Mimarlık ofisi` profiliyle taranmasını, anlık **TR ↔ EN** dil geçişini, **Yalnızca işaretlenenler** filtresini, canlı aramayı (`fiyat`), `.zipfreniignore` ile dosya susturmayı ve inceleme listesinin panoya kopyalanmasını göstermektedir.*

### Ekran Görüntüsü

![ZipFreni Ekran Görüntüsü](assets/screenshot.png)

---

## Neden ZipFreni?

Teslimat aşamasında hazırlanan arşivlere yanlışlıkla eklenen tek bir dosya ciddi veri sızıntısına veya ticari hataya yol açabilir:

- Proje klasörünü sıkıştırırken arada kalan `.env`, `*.pem`, `id_rsa` veya `.git/` geçmişi
- Müşteriye gönderilmemesi gereken `fiyat-teklifi.xlsx`, `maliyet.xlsx` veya `müşteri-notları.txt` dosyaları
- Mimarlık ve tasarım ofislerinde yalnızca PDF/görsel teslim edilmesi gerekirken pakete karışan `.dwg`, `.rvt`, `.skp`, `.psd` kaynak dosyaları
- Yazılım paketlerinde unutulan `node_modules/`, `.venv/`, `__pycache__/` veya `.log` dosyaları
- Olağan dışı arşiv yolları (`../`, mutlak yollar, kontrol karakterleri), TAR sembolik/sabit bağlantıları (*symlink/hardlink*), şifreli kayıtlar, yinelenen dosya adları veya olağan dışı sıkıştırma oranları

ZipFreni, gönder düğmesine basmadan önce son bir **fren** görevi görür.

---

## Özellikler

### Çekirdek Tarama ve Güvenlik (`scanner.py`)
- **Salt okunur ve %100 yerel:** Varsayılan modda yalnızca arşiv üst verisini (`zipfile.infolist()` / `tarfile.getmembers()`) okur; üye içeriğine dokunmaz, kaynak arşivin SHA-256 özeti değişmez. Ağ erişimi, hesap, telemetri veya yapay zekâ yoktur.
- **ZIP + TAR desteği:** `.zip`, `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tbz2`, `.tar.xz`, `.txz` arşivlerini tek arayüz ve CLI üzerinden tarar.
- **Sıfır çalışma zamanı bağımlılığı:** Yalnızca Python standart kütüphanesi ile çalışır.
- **Türkçe / İngilizce tam yerelleştirme (`i18n.py`):** Hem arayüz hem CLI hem de kural açıklamaları `TR` / `EN` olarak anında değiştirilebilir; Türkçe harf katlama (`İ / I / ı / i`) korunur.
- **Dört hazır teslimat profili (`rules.json`):**
  - `Genel` (`general`): Gizli anahtarlar, `.env`, `.git`, parolalar, veri tabanları, yedekler, iç arşivler, işletim sistemi artıkları (`.DS_Store`, `Thumbs.db`).
  - `Mimarlık ofisi` (`architecture`): Genel kurallara ek olarak `.dwg`, `.rvt`, `.skp`, `.3dm`, `.pln`, `.psd`, `.ai`, `.xlsx`.
  - `Yazılım projesi` (`software`): Genel kurallara ek olarak `node_modules`, `__pycache__`, `.venv`, `.vscode`, `.idea`, `*.log`.
  - `Yalnızca PDF ve Görsel` (`pdf_and_images`): **Özel uzantı beyaz listesi (*allowlist*)** politikası — yalnızca `.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp` uzantılarına izin verir, dışındakileri işaretler.
- **İzin listesi (`.zipfreniignore`):** Bilinçli olarak teslim edilen dosya kalıplarını (`*.xlsx`, `taslak/*`) satır bazlı susturma. Güvenlik gereği yol dışına çıkma (`../`), kontrol karakteri ve TAR symlink uyarıları susturulamaz.
- **İsteğe bağlı iç-ZIP üst veri kontrolü (`--nested-depth 1..3`):** Varsayılan kapalıdır (`0`). Açıldığında şifresiz ve 32 MiB altındaki iç içe `.zip` arşivlerinin yalnızca dizin başlıklarını bellekte inceler; diske hiçbir dosya çıkarmaz.
- **Güvenlik ve yapı kontrolleri:** Yol dışına çıkma (`../`, `/...`, `C:\...`), kontrol/null karakterleri, TAR symlink/hardlink ve özel aygıt kayıtları, şifreli kayıt bayrağı, kanonik yinelenen yollar ve olağan dışı sıkıştırma oranı kontrolleri.

### Masaüstü Arayüzü (`main.py`)
- **Yerel sürükle-bırak (Windows):** Harici paket gerektirmeden (Win32 `ctypes`) ZIP veya TAR dosyasını pencereye bırakarak anında tarama.
- **Anlık TR / EN dil seçimi:** Üst çubuktan tek tıkla dil değiştirme.
- **Arayüz içi kural ve profil düzenleyici (`Kurallar…`):** `rules.json` dosyasını elle düzenlemeden yeni profil ekleme, uzantı beyaz listesi tanımlama, kural ekleme/silme ve JSON içe/dışa aktarma.
- **Arayüz içi izin listesi penceresi (`İzin listesi…`):** `.zipfreniignore` kalıplarını düzenleme, dosyadan yükleme ve kaydetme.
- **Canlı filtreleme, arama ve sıralama:** `Yalnızca işaretlenenler`, `İç ZIP'leri incele`, canlı arama (`Esc` ile temizleme) ve sütun başlığına tıklayarak sıralama (`▲` / `▼`).
- **Paylaşılabilir raporlar (`reporting.py`):** Seçili kayıtları veya tüm taramayı çevrimdışı tek sayfalık **HTML**, **Markdown (`.md`)**, **CSV** veya **TXT** olarak dışa aktarma.

### Otomasyon ve Paketleme
- **Yeniden kullanılabilir GitHub Action (`action.yml`):** Sürüm arşivlerini CI/CD hattında otomatik kontrol eder ve sonucu `$GITHUB_STEP_SUMMARY` alanına yazar.
- **Tek tıkla taşınabilir Windows `.exe` (`build.py` & `release.yml`):** Etiketlenen sürümlerde (`v*`) PyInstaller ile tek dosya `ZipFreni-windows-x64.exe` ve SHA-256 doğrulama dosyası üretir.

---

## Kurulum ve Hızlı Başlangıç

Python **3.11, 3.12 veya 3.13** yeterlidir. Ek paket kurulumu gerekmez.

```bash
git clone https://github.com/seydivakkas/ZipFreni.git
cd ZipFreni
```

### Masaüstü Arayüzü (GUI)

**Windows 11:**

```powershell
python main.py
# İngilizce arayüz ile açmak için:
python main.py --lang en
```

**Linux / macOS:**

```bash
python3 main.py
```

*(Linux dağıtımlarında Tkinter ayrı paket olabilir: `sudo apt install python3-tk`)*

Bir arşivi doğrudan açılışta taramak için argüman olarak verebilirsiniz:

```bash
python main.py examples/risky_delivery.zip
```

**Klavye kısayolları:** `Ctrl+O` arşiv seç • `Space` / `Enter` satır seç • `Ctrl+C` seçili listeyi kopyala • `Esc` arama kutusunu temizle.

---

### Komut Satırı Kullanımı (CLI)

```bash
# Temel ZIP taraması
python scanner.py examples/risky_delivery.zip --profile architecture

# TAR.GZ arşivi ve özel uzantı beyaz listesi
python scanner.py examples/sample_delivery.tar.gz --profile pdf_and_images --lang en

# İç içe ZIP üst verilerini derinlik=2 ile inceleme ve yalnızca kritik uyarılarda hata verme
python scanner.py release.zip -p software --nested-depth 2 --fail-on high

# .zipfreniignore ile tarama + tek sayfalık HTML ve Markdown rapor üretme
python scanner.py examples/risky_delivery.zip -p architecture --ignore .zipfreniignore --report-html rapor.html --report-md rapor.md

# Otomasyon / CI için JSON çıktısı
python scanner.py examples/risky_delivery.zip -p software --only-risk --json
```

**Çıkış kodları (*Exit Codes*):**

| Kod | Anlam |
| --- | --- |
| `0` | Arşiv tarandı, tetikleyici uyarı bulunmadı (`--fail-on` eşiğine göre). |
| `1` | En az bir tetikleyici **Kritik uyarı** (veya `--fail-on any` için **İncele**) kaydı bulundu. |
| `2` | Tarama hatası (geçersiz arşiv, boyut/kayıt sınırı aşımı veya hatalı kural dosyası). |

---

### GitHub Action Kullanımı (Pre-Release Kontrolü)

Sürüm arşivlerinizi yayınlamadan önce kendi iş akışınızda doğrudan kullanabilirsiniz:

```yaml
- name: Teslimat arşivini ZipFreni ile kontrol et
  uses: seydivakkas/ZipFreni@main
  with:
    archive: dist/my-release.zip
    profile: software
    lang: en
    nested-depth: '1'
    fail-on: high
    report-markdown: dist/zipfreni-report.md
    report-html: dist/zipfreni-report.html
```

---

### Taşınabilir Windows `.exe` Oluşturma

Yerel bilgisayarınızda tek dosya `.exe` paketlemek için:

```powershell
python -m pip install pyinstaller
python build.py
```

Çıktı `dist/ZipFreni.exe` ve `dist/ZipFreni.exe.sha256` olarak oluşturulur. `ZipFreni.exe` yanına kendi `rules.json` dosyanızı koyarsanız uygulama otomatik olarak onu kullanır.

---

## Kuralları Özelleştirme (`rules.json`)

Klasik kural listesi biçimi ve beyaz liste (*allowlist*) uzantı politikası biçimi birlikte desteklenir:

```json
{
  "general": [
    {"pattern": ".env", "level": "high", "reason": "Hassas yapılandırma adı", "reason_en": "Sensitive environment config file"}
  ],
  "pdf_and_images": {
    "label_tr": "Yalnızca PDF ve Görsel",
    "label_en": "PDF & Images Only",
    "allowed_extensions": [".pdf", ".png", ".jpg", ".jpeg", ".webp"],
    "disallowed_level": "review",
    "rules": []
  }
}
```

Aynı ayarları arayüzdeki **Kurallar…** düğmesinden de düzenleyebilir, içe/dışa aktarabilirsiniz.

---

## Gizlilik ve Güvenlik İlkeleri

- **Yerel tam yol gizliliği:** Üretilen JSON, Markdown ve HTML raporları yalnızca arşivin dosya adını (*basename*, örn. `teslimat.zip`) içerir; bilgisayarınızdaki kullanıcı adı veya klasör yolu (`C:\Users\...`) raporlara yazılmaz.
- **Çevrimdışı ve XSS korumalı HTML raporu:** HTML raporları sıfır harici CDN/yazı tipi bağlantısı içerir ve güvenilmeyen arşivlerdeki kötü amaçlı dosya adları (`<script>...`) `html.escape` ile kaçırılır.
- **Sınırlar:** En fazla **256 MiB** arşiv boyutu, **20.000** toplam kayıt ve iç-ZIP modunda en fazla **32 MiB / derinlik 3** desteklenir.
- **DLP veya antivirüs değildir:** Zararlı yazılım taraması veya içerik tabanlı DLP aracı değildir; teslimat öncesi hızlı üst veri farkındalık kontrolüdür.

---

## Proje Mimarisi

```text
ZipFreni/
├── main.py                      # Tkinter masaüstü arayüzü, Windows DnD, kural/ignore düzenleyiciler
├── scanner.py                   # Salt okunur ZIP/TAR üst veri tarayıcısı + CLI giriş noktası
├── reporting.py                 # Gizlilik korumalı çevrimdışı HTML, Markdown, CSV ve TXT raporlayıcı
├── i18n.py                      # Türkçe / İngilizce yerelleştirme sözlükleri
├── rules.json                   # Profil tabanlı kural ve uzantı beyaz listesi tanımları
├── build.py                     # PyInstaller tek dosya Windows .exe paketleme betiği
├── action.yml                   # Yeniden kullanılabilir GitHub Actions kontrol adımı
├── examples/
│   ├── generate.py              # Sentetik ZIP ve TAR.GZ demo üreticisi
│   ├── clean_delivery.zip       # Temiz örnek ZIP (sentetik)
│   ├── risky_delivery.zip       # Riskli örnek ZIP (sentetik)
│   └── sample_delivery.tar.gz   # Temiz örnek TAR.GZ (sentetik)
├── tests/
│   └── test_scanner.py          # 26 birim, güvenlik, TAR, iç-ZIP, CLI ve rapor testi
├── assets/
│   ├── demo.gif                 # Canlı v1.0.0 arayüz tanıtım GIF'i
│   └── screenshot.png           # Güncel v1.0.0 uygulama ekran görüntüsü
├── .github/workflows/
│   ├── ci.yml                   # Windows, Linux ve macOS test + GitHub Action doğrulama hattı
│   └── release.yml              # v* etiketlerinde Windows taşınabilir .exe yayınlama hattı
├── TEST_RESULTS.md              # Yerel doğrulama kayıtları
└── LICENSE                      # Özel Lisans — Tüm Hakları Saklıdır
```

---

## Test ve Geliştirme

```bash
# Sentetik demo arşivlerini yeniden üret
python examples/generate.py

# Tüm birim, güvenlik, TAR, iç-ZIP, rapor ve CLI testlerini çalıştır
python -m unittest discover -s tests -v
```

---

## Yol Haritası Durumu

### v0.3.0 — Kullanılabilirlik ve Paketleme
- [x] **Sürükle-bırak desteği:** Windows'ta harici bağımlılıksız yerel Win32 sürükle-bırak ile anında tarama.
- [x] **Tek tıkla çalıştırılabilir paket:** `build.py` + `.github/workflows/release.yml` ile PyInstaller tabanlı taşınabilir Windows `.exe` ve SHA-256 üretimi.
- [x] **İngilizce / Türkçe dil seçimi:** `i18n.py` ile anlık çift dilli arayüz, CLI ve kural açıklamaları.
- [x] **İzin listesi (*Allowlist* / `.zipfreniignore`):** Otomatik/manuel `.zipfreniignore` desteği ve arayüz düzenleyicisi.

### v0.4.0 — Kural Yönetimi ve Genişletilmiş Arşiv Desteği
- [x] **Arayüz içi kural düzenleyici:** Profil oluşturma/silme, uzantı beyaz listesi, kural ekleme/silme ve JSON içe/dışa aktarma.
- [x] **`.tar`, `.tar.gz` / `.tgz` desteği:** Python `tarfile` ile salt okunur üst veri + symlink/hardlink/aygıt güvenlik kontrolleri.
- [x] **Özel uzantı politikası:** `pdf_and_images` gibi beyaz liste (*allowlist*) teslimat profilleri.

### v1.0.0 — Ekip ve Otomasyon Entegrasyonu
- [x] **İsteğe bağlı iç-ZIP üst veri kontrolü:** Derinlik (`1..3`) ve boyut (`32 MiB`) sınırlı bellek içi dizin başlığı taraması.
- [x] **GitHub Action / Pre-release kontrol adımı:** `action.yml` ile yeniden kullanılabilir CI adımı ve `$GITHUB_STEP_SUMMARY` entegrasyonu.
- [x] **HTML / Markdown özet raporu:** Çevrimdışı, XSS korumalı ve yerel yolları gizleyen tek sayfalık HTML & Markdown raporları.

---

## Geri Bildirim ve Hata Bildirimi

Hata bildirimleri, yeni teslimat profili önerileri ve geliştirme fikirleri için GitHub **Issues** bölümünü kullanabilirsiniz.

---

## Lisans

**ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR**

Telif Hakkı © 2026 Seydi Eryılmaz ([@seydivakkas](https://github.com/seydivakkas)).

Bu yazılım ve ilgili tüm dosyalar yalnızca GitHub üzerinde görüntüleme ve kişisel öğrenim amacıyla paylaşılmıştır. Yazarın açık yazılı izni olmaksızın kopyalanamaz, çoğaltılamaz, değiştirilemez, dağıtılamaz veya ticari/ticari olmayan projelerde kullanılamaz. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
