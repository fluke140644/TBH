# TBH Trainer — Derleme Rehberi (Build Guide)

Bu proje **PyInstaller** ile derlenir. Konsolsuz, tek dosya GUI trainer üretir.
**Python klasöre gömülü geldiği için ayrıca hiçbir şey kurmana gerek yok.**

> Dağıtılan tek dosya: **`dist\TBH-Trainer.exe`**

---

## 0. Gereksinimler

- **Windows 10/11 (64-bit)**
- Başka bir şey YOK. Python (3.12) + gerekli kütüphaneler (`tkinter`, `frida`,
  `cryptography`, `pyinstaller`) zaten `python\` alt klasöründe gömülü geliyor.

> ⚠️ `python\` klasörünü silme/taşıma — derleme onu kullanıyor.

---

## 1. Derleme (tek tık)

```
build_panel.bat
```

Bu dosya:
1. Açık `TBH-Trainer.exe`'yi kapatır (dosya kilidi önleme)
2. Gömülü Python ile `src/*.js` → `hooks/*.enc` şifreler (`agent.enc` dahil)
3. PyInstaller ile `panel.py` → `dist\TBH-Trainer.exe` (onefile, `--noconsole`)

`hooks/` + `data/items.json` exe içine gömülür. İlk derleme birkaç dakika sürebilir.

> Sadece hook'ları yeniden şifrelemek istersen `RUN-BUILD.bat` çalıştır
> (PyInstaller derlemesi yapmaz, sadece `build.py`).

### Sık karşılaşılan hatalar
| Hata | Çözüm |
|------|-------|
| `Gomulu Python bulunamadi` | `python\` klasörünü silmişsin — klasörü orijinal haline getir |
| `Erisim engellendi` (exe yazılamıyor) | Çalışan `TBH-Trainer.exe`'yi kapat |

---

## 2. Proje yapısı

```
panel.py               -> Ana program (GUI trainer, derlenen kaynak)
src/*.js               -> Hile (hook) kaynak kodları
build.py               -> src/*.js -> hooks/*.enc şifreler
hooks/*.enc            -> Şifreli hook'lar (exe içine gömülür)
data/items.json        -> Item kataloğu (exe içine gömülür)
python\                -> Gömülü Python 3.12 + kütüphaneler (SILME)
RUN-BUILD.bat          -> sadece hooks/*.enc günceller
build_panel.bat        -> PyInstaller ile derler -> dist\TBH-Trainer.exe
dist\TBH-Trainer.exe   -> Derleme çıktısı (build sonrası oluşur)
```

---

## 3. Çıktıyı dağıtırken

Derleme bitince oluşan `dist\TBH-Trainer.exe`'yi paylaş. Lisans/UUID sistemi yok —
exe açılınca direkt çalışır, tüm özellikler açık. Kullanıcı sadece exe'yi çalıştırır
(oyun açıkken).

---

## 4. Önemli notlar (dürüstçe)

- Frida enjeksiyonu davranış-temelli AV motorları (Defender, DeepInstinct) tarafından
  işaretlenebilir — bu aracın gerçek davranışı olduğu için derleme aracıyla "çözülmez".
- VirusTotal'da bazı motorlar uyarı verebilir; bu beklenen bir durum.
