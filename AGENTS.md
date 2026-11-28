# AGENTS.md — ekip ve ajan iş bölümü

3 kişilik ekip, her kişi kendi ajanıyla (Claude, vb.) çalışır. **Bu dosya ortaktır, repoda durur.**
Önce `ARCHITECTURE.md`'yi oku (kilitli kararlar orada, burada tekrar yazılmaz), sonra bu dosyayı.
Kişisel durum notların (`PROGRESS.md`, `CLAUDE.md`) yerelde kalır, commit'lenmez.

## 1. Roller ve dosya sahipliği

Bir dosyanın tek sahibi var. **Başkasının dosyasını düzenleme**: ihtiyacın olan değişikliği sahibine yaz
(issue/mesaj), o yapsın. Bu merge çakışmalarını önler ve savunmada "bunu kim yazdı" sorusunu net tutar.

| Rol | Alan | Sahip olduğu dosyalar |
|---|---|---|
| **A** | Çekirdek + GA | `src/medidrone/{instance,solution,clarke_wright,split,ga,exact}.py`, `tests/` içinde bunların testleri |
| **B** | Tabu Search | `src/medidrone/tabu.py`, `tests/test_tabu.py`, TS parametre çalışması betiği |
| **C** | Teori + deney + rapor | `src/medidrone/viz.py`, `experiments/*`, `results/*`, `report/*`, slaytlar |

Ortak dosyalar (`ARCHITECTURE.md`, `AGENTS.md`, `README.md`, `requirements.txt`, `pyproject.toml`): değişmeden önce
ekibe haber ver, tek kişi değiştirsin, diğerleri `main`'i çeksin.

Durum (güncel tutulur): A'dan hazır olanlar `Instance`/`load_vrp`/`build_instance`, `cost`/`check`, `clarke_wright`,
`split`/`split_penalized`. A'da henüz yok: `ga.py`, `make_medidrone`, `exact.py`, `Result` dataclass.

## 2. A'dan B ve C'ye teslim edilecekler (sözleşme)

Arayüzler `ARCHITECTURE.md` Bölüm 3'te. Burada kim neyi bekliyor:

| Kim bekliyor | Neyi | Durum |
|---|---|---|
| B, C | `Instance`, `load_vrp`, `cost`, `check` | hazır |
| B | `clarke_wright(inst)` (TS başlangıcı) | hazır |
| B, C | `Result` dataclass (`best_sol, best_cost, iters, elapsed, trace`) | **A yapacak** (ilk iş, GA'dan önce) |
| C | `make_medidrone(seed)`, tiny instance'lar + `exact.py` | A yapacak |
| C | `run_ga(...)` | A yapacak, imza `ARCHITECTURE.md` 3 |
| C | `run_ts(...)` | B yapacak, imza `ARCHITECTURE.md` 3 |

İmzayı değiştirmen gerekirse önce ekibe sor, `ARCHITECTURE.md`'yi güncelle, sonra kodu.
B, A'nın parçası gelene kadar `Result` için kendi geçici taslağını kullanabilir ama `tabu.py` dışına koymasın.

## 3. Ortak kurallar (her ajan için)

- **Çözüm formatı** `list[list[int]]`, müşteri id 1..n, depo (0) yazılmaz.
- Benchmark mesafesi `nint`, takım instance'ı float. Mesafeyi kendin hesaplama, `inst.dist` kullan.
- Hazır VRP/metaheuristik kütüphanesi yok (OR-Tools, PyVRP, HGS, jMetal...). Kendi kodumuz.
- Raporlanan her çözüm önce `check()`'ten geçer. `check()` hata verirse sonuç CSV'ye yazılmaz.
- Tuning seed'leri 1000+, final koşular 1–10. İkisini karıştırma.
- Python 3.12, `.venv`. Test: `.venv/bin/pytest`. Her yeni davranışın testi olur (delta == tam yeniden hesap, Split == brute force gibi).
- Küçük adımlar, büyük tek seferlik rewrite yok. Kod ve test birlikte gelir.
- Kodu **kendi sahip olduğun** modülde yaz; diğerinin modülünü import et, kopyalama.
- Bir fonksiyonu başkasından uyarladıysan docstring'e kaynağı yaz (PDF kuralı: hangi kısım bizim, hangisi uyarlama).
- AI kullanımı: Ek B için prompt'ları ve hangi parçada kullanıldığını `report/ai_usage.md`'ye ekle (C derler, herkes kendi satırını ekler).

## 4. Git

- Her rolün kendi branch'i: `a/core-ga`, `b/tabu`, `c/experiments`. `main`'e PR ile girer, en az bir kişi bakar.
- Branch başına dosya sahipliği ayrı olduğu için çakışma beklenmez. Çıkarsa ortak dosyadadır, sahibine sor.
- Ajanlar `git commit` / `git push` yapmaz; insan yapar (ya da açıkça isterse). Ajan değişiklikleri stage edip commit mesajı önerebilir.
- Commit mesajında `Co-Authored-By: Claude` trailer'ı yok (repo, GitHub contributor listesini temiz tutuyor).
- Repo private. Ders kodu, hoca adı, öğrenci numarası repoya yazılmaz.

## 5. Oturum akışı (her ajan için)

1. `git pull`, `.venv/bin/pytest` yeşil mi bak.
2. `ARCHITECTURE.md`'de kararlara bak; kendi rolünün "sıradaki" işini seç.
3. Küçük adım → test → çalıştır.
4. Karar çıkarsa: önce ekibe sor, sonra `ARCHITECTURE.md`'ye yaz, sonra kodla.
5. Bitirince kendi `PROGRESS.md`'ni güncelle (yerel).

## 6. Takvim özeti

| Tarih | A | B | C |
|---|---|---|---|
| 28–30 Kas | `Result`, `make_medidrone`, GA başlangıcı | TS iskeleti (stub'la), hamleler + delta testleri | M1 (teori, seed hesabı, instance grafiği) |
| 1–4 Ara | GA → **M2 demosu (A-n32-k5)** | TS: relocate/swap/2-opt, tabu listesi | `run_main.py`, tiny betikleri, CSV şeması |
| 5–8 Ara | GA tune, `exact.py` | TS tamam (λ adaptif), parametre çalışması | Görev 6 ölçüm betikleri |
| 9–11 Ara | Hata düzeltme | Hata düzeltme | Tam koşu, grafikler |
| 12–13 Ara | Pseudocode (CW, Split, GA) → C'ye | Pseudocode (TS) → C'ye | Rapor, slayt, README, Ek A/B → **13 Ara 23:59** |

Savunma: herkes her parçayı açıklayabilmeli. Haftalık 30 dk "birbirine anlat" oturumu yapılır.
