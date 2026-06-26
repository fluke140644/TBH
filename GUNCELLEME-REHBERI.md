# 🔄 Oyun Güncellendiğinde Trainer Nasıl Güncellenir? (Detaylı Rehber)

Oyun (Task Bar Hero) her güncellendiğinde içindeki `GameAssembly.dll` ve
`global-metadata.dat` değişir. Bu yüzden trainer'ın kullandığı **RVA adresleri** ve
**field offset'leri** kayar → trainer çalışmaz veya yanlış çalışır.

İyi haber: adresleri **elle aramana gerek yok**. `tools/resolve_offsets.py` scripti
yeni dump'tan adresleri **otomatik bulup** `src/agent.js`'i günceller. Sadece script
"ELLE BAK" dediği nadir durumlarda yapay zekadan yardım alırsın (aşağıda hazır prompt var).

---

## 📋 ÖZET (deneyimli isen)

```
1) Yeni dump.cs üret      -> Il2CppDumper ile (GameAssembly.dll + global-metadata.dat)
2) dump.cs'i koy          -> dUMPER\dump.cs
3) Adresleri çöz          -> python\python.exe tools\resolve_offsets.py
4) Yaz                    -> python\python.exe tools\resolve_offsets.py --write
5) "ELLE BAK" varsa       -> yapay zekaya sor (prompt aşağıda)
6) Yeniden derle          -> build_panel.bat
7) Test et                -> oyunu aç, exe'yi çalıştır
```

Detaylar aşağıda ⬇️

---

## ADIM 1 — Il2CppDumper'ı indir

1. Şu adrese git: **https://github.com/Perfare/Il2CppDumper/releases**
2. En son sürümde **`Il2CppDumper-net8-x64-vX.X.X.zip`** (veya `win-x64`) dosyasını indir.
3. Bir klasöre çıkar (örn. `C:\Il2CppDumper`).
4. **.NET 8 Desktop Runtime** gerekebilir — çalışmazsa
   https://dotnet.microsoft.com/download/dotnet/8.0 adresinden "Desktop Runtime x64" kur.

> Not: "self-contained" sürümü indirirsen .NET kurmana gerek kalmaz, direkt çalışır.

---

## ADIM 2 — Oyunun dosyalarını bul

Il2CppDumper iki dosyaya ihtiyaç duyar:

| Dosya | Nerede |
|---|---|
| `GameAssembly.dll` | Oyunun ana klasöründe |
| `global-metadata.dat` | `<oyun>\<Oyun>_Data\il2cpp_data\Metadata\global-metadata.dat` |

**Oyun klasörünü bulmak (Steam):**
Steam → Kütüphane → oyuna sağ tık → **Yönet → Yerel dosyalara göz at**.
Açılan klasörde `GameAssembly.dll` var. `..._Data\il2cpp_data\Metadata\` içinde de
`global-metadata.dat` var.

---

## ADIM 3 — dump.cs üret

1. `Il2CppDumper.exe`'yi çalıştır.
2. Sırayla sorar (ya da sürükle-bırak):
   - Önce **`GameAssembly.dll`**'i seç
   - Sonra **`global-metadata.dat`**'i seç
   - Çıktı klasörü sorarsa bir klasör seç (örn. masaüstünde `dump-cikti`)
3. Bitince çıktı klasöründe şu dosyalar oluşur:
   `dump.cs`, `il2cpp.h`, `script.json`, `stringliteral.json`, ...
4. Bize sadece **`dump.cs`** lazım.

**En kolay yol:** `GameAssembly.dll` ve `global-metadata.dat`'ı Il2CppDumper.exe'nin
üstüne birlikte sürükle-bırak → dump'lar otomatik çıkar.

---

## ADIM 4 — dump.cs'i yerine koy

Trainer klasöründe **`dUMPER`** adında bir klasör oluştur (yoksa) ve yeni `dump.cs`'i
içine kopyala:

```
TBH-Trainer-paylas\
 └─ dUMPER\
     └─ dump.cs   <-- yeni dump buraya
```

> `resolve_offsets.py` varsayılan olarak `dUMPER\dump.cs`'e bakar. Farklı yerdeyse:
> `... tools\resolve_offsets.py --dump "C:\yol\dump.cs"`

---

## ADIM 5 — Adresleri OTOMATİK çöz

Trainer klasöründe **cmd** aç (klasör yolunu adres çubuğuna `cmd` yazıp Enter) ve çalıştır:

```
python\python.exe tools\resolve_offsets.py
```

Bu bir tablo yazdırır. Her satır bir hedef:

```
HEDEF               YENI RVA      AGENT/ESKI    DURUM
----------------------------------------------------------
edg_shared          0xBFE930      0xBFE930      ayni
monster_gpx         0xC09120      0xC05780      DEGISTI/yeni      <- adres kaymış (normal)
spawn_3             -             0x909AB0      !! eslesme yok -> ELLE BAK   <- AI gerekecek
```

- **ayni / DEGISTI/yeni** → script hallediyor, sorun yok.
- **`!! ... ELLE BAK`** → bunu script bulamadı, ADIM 7'de yapay zekaya soracaksın.

Tablonun altında **field offset** kontrolü de var:
```
FIELD                     DUMP      DURUM
Monster.MonsterType       0x3C0     JS'te var (ok)
DamageInfo.OriginDamage   0x10      !! YOK: agent.js -> offset kaymis, elle guncelle
```
"YOK" diyenler de AI ile düzeltilecek (ADIM 7).

---

## ADIM 6 — Bulduklarını YAZ

Tablo çoğunlukla temizse (sadece "ayni/DEGISTI" varsa), yaz:

```
python\python.exe tools\resolve_offsets.py --write
```

Bu, `src\agent.js` içindeki RVA tablosunu otomatik günceller.

> ⚠️ "ELLE BAK" olan hedef varsa script **yazmayı reddeder**. Önce ADIM 7'yi yap,
> agent.js'i elle/AI ile düzelt, sonra tekrar `--write` çalıştır (ya da kalanları
> zaten AI ile yazdıysan direkt ADIM 8'e geç).
>
> ⚠️ **Field offset'leri otomatik YAZILMAZ** — onları her zaman elle/AI ile
> `src\agent.js`'teki `OFF = { ... }` tablosunda düzeltirsin.

---

## ADIM 7 — "ELLE BAK" çıkanlar için YAPAY ZEKAYA SOR

Script bir hedefi bulamadıysa (isim/imza çok değişmişse) veya bir field offset kaydıysa,
**aramakla uğraşma** — ChatGPT / Claude / Gemini'ye sor. Aşağıdaki hazır prompt'u kullan:

### 🤖 Hazır Prompt (kopyala-yapıştır)

> Aşağıda bir Unity IL2CPP oyununun `dump.cs` dosyasından bir bölüm ve benim Frida
> trainer'ımın `agent.js` adres tablosu var. Oyun güncellendi, bir hedefin RVA adresini
> (veya field offset'ini) bulamadım. Metot/field **isimleri her güncellemede değişiyor**,
> bu yüzden isimle değil **imza + class hiyerarşisi** ile eşleştir.
>
> **Bulmam gereken:** `<buraya HEDEFİN ADINI ve script'in yazdığı açıklamayı yapıştır,
> örn: spawn_3 = "uz.uc AddItemResult(int,ulong,int=1,bool=False) [match 2]">`
>
> **dump.cs ilgili bölüm:**
> ```
> <buraya dump.cs'ten ilgili class'ın TAMAMINI yapıştır>
> ```
>
> **agent.js mevcut tablo:**
> ```
> <buraya agent.js'teki RVA = {...} veya OFF = {...} tablosunu yapıştır>
> ```
>
> Bana net şekilde söyle: hangi satırı (`xxx: 0x...`) hangi yeni değerle değiştireceğim?
> Sadece "şu satır → şu yeni değer" formatında cevap ver.

### dump.cs'te ilgili bölümü nasıl bulurum?

- `dump.cs`'i Not Defteri / VS Code ile aç.
- **Ctrl+F** ile imzadaki sabit kısmı ara. Örnekler (isimler değişir, imza sabit):
  - Item spawn → `AddItemResult` ara
  - Hasar → `DamageInfo a, bool b` ara
  - Hız → `set_timeScale` ara
  - Field offset → ilgili class adını ara (örn. `class Monster : Unit`), altındaki
    `// 0x...` offset'lerine bak.
- O class'ın `{` ile `}` arasındaki tüm bloğunu kopyalayıp prompt'a yapıştır.

AI sana "şu satır → şu değer" der; sen `src\agent.js`'i açıp o satırı elle değiştirirsin.

---

## ADIM 8 — Yeniden derle

Tüm adresler güncellendikten sonra:

```
build_panel.bat   (çift tıkla)
```

`dist\TBH-Trainer.exe` yeniden oluşur.

---

## ADIM 9 — Test et

1. Oyunu aç, **ana ekrana** gel (savaşa girebileceğin yere).
2. `dist\TBH-Trainer.exe`'yi çalıştır.
3. Panel "Attached: ... (PID ...)" yazıyorsa bağlandı demektir.
4. God Mode / hız / item spawn dene. Çalışıyorsa güncelleme tamam ✅
5. Çalışmayan bir özellik varsa → o özelliğin RVA'sı hâlâ yanlış; ADIM 5-7'yi o hedef
   için tekrarla.

---

## 🆕 BONUS — Item listesi güncelleme (yeni itemler eklendiyse)

Oyuna yeni itemler geldiyse, item kataloğunu tazele:

```
python\python.exe tools\fetch_items.py
```

Bu `data\items.json`'u günceller (item kaynağından çeker). Sonra tekrar `build_panel.bat`.

---

## 📌 Önemli Notlar

- **İsimlere güvenme:** `edg`, `gpx`, `kno`, `wm`, `va.ud` gibi isimler her güncellemede
  değişir. Bu yüzden hep imza + class yapısı ile eşleştiriyoruz (script de, AI de böyle yapar).
- **Field offset'leri kayabilir** ama nadiren. Script "YOK" demezse ellemene gerek yok.
- **Birden fazla aday (match 0/1/2/3):** bazı hedeflerde aynı imzadan birkaç fonksiyon var
  (örn. item spawn'da 4 aday). Hepsi yakalanır; trainer hepsini dener. Aday sayısı
  azaldıysa (örn. 4 → 2) script "eslesme yok" der; o zaman `agent.js`'te o satırı silmek
  yerine var olan en yakın adaya eşitleyebilirsin (AI'ya sorman en sağlıklısı).
- Sorun çıkarsa: hangi özelliğin çalışmadığını not et, sadece o hedefin RVA'sını kontrol et.
- `dUMPER\dump.cs` çok büyük (yüzlerce MB olabilir) — bu normal, sadece referans.

---

**Özetle:** %90 durumda sadece 3 komut yeter:
`resolve_offsets.py` → `resolve_offsets.py --write` → `build_panel.bat`.
Geri kalan %10 için yukarıdaki AI prompt'unu kullan.
