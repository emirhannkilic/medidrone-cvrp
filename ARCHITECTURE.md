# ARCHITECTURE.md — medidrone-cvrp

CMP 3005 Term Project (Fall 2026–27): CVRP, Clarke–Wright + GA (giant tour + Split) + Tabu Search.
Spec: `docs/CMP3005_Term_Project_2026-27.pdf`. Team: 3 people.

**Bu dosyadaki kararlar kilitlidir.** Sapmak gerekirse önce ekipçe konuş, sonra bu dosyayı güncelle, sonra kodu değiştir.

Deadlines: M1 (önerilen) 20 Kas — geçti, hemen yaz · M2 demo 4 Ara · Final 13 Ara 23:59 (Teams) · Savunma: dönemin son dersi.

---

## 1. Kilitli kararlar

| # | Karar | Gerekçe |
|---|---|---|
| D1 | **Python 3 + Numba** (sıcak döngüler `@njit`) | TS'te iterasyon başına ~n² aday hamle var; saf Python'da 60 sn'de çok az iterasyon yapar. Numba solver kütüphanesi değil, kurallara uyar. |
| D2 | Çözüm = `list[list[int]]`, depo (0) **yazılmaz**, müşteriler 1..n | Checker ve CSV çıktısı için tek ortak format. Algoritmalar içeride kendi yapısını kullanabilir, dışarıya bu formatta verir. |
| D3 | **Split cezalı, K+2 katmanlı** (`split_penalized`): DP durumu `(rota sayısı, giant tour pozisyonu)`, en fazla K+2 rota, fitness = maliyet + P·max(0, rota − K). Karmaşıklık O((K+2)·n·L). **Raporlanan nihai çözüm K-feasible olmak zorunda** (cezasız, `check()` geçer). Sert limitli `split(max_routes=K)` yardımcı olarak durur (test/son cilalama). | (Revize 28 Kas.) Sert K limiti sıkı instance'larda GA'yı kilitliyor: 300 rastgele giant tour'dan K rotaya bölünebilenler A-n32: 300, **A-n45-k6: 0** (Σq=593, K·Q=600), A-n60: 132, A-n80: 74; CW tour'u da A-n45'te bölünemiyor. K+2 katmanıyla hepsi sonlu fitness alıyor. TS'teki λ-ceza (D4) ile aynı mantık. L = rota başına max müşteri. |
| D4 | **TS kapasite yönetimi: λ-ceza ile infeasible'a izin ver, λ adaptif** | Sıkı instance'larda yalnızca feasible hamlelerle arama sıkışır. Adaptasyon: feasible'a çok düşersen λ↓, uzun süre infeasible kalırsan λ↑. Aspirasyon yalnızca **feasible** yeni global en iyiyi kabul eder. Raporda gerekçelendirilecek. |
| D5 | **Benchmark mesafesi `nint`** (en yakın tam sayı), takım instance'ı **float** | CVRPLIB BKS değerleri yuvarlanmış mesafeyle verilir; yuvarlamazsan gap yanlış çıkar. |
| D6 | Mesafe matrisi önceden hesaplanır (`float64`, (n+1)×(n+1)); benchmark'ta tam sayı değerli | O(1) erişim, delta hesabı için şart. |
| D7 | **Eşit wall-clock bütçesi**: n ≤ 50 → 30 sn, n > 50 → 60 sn; 10 seed/instance/algoritma | PDF protokolü. Numba JIT derlemesi **zamanlayıcıdan önce** ısıtılır (warm-up), bütçeye dahil değil. |
| D8 | Sonuçlar tek CSV şemasında, her koşu bir satır | Rapor tabloları ve grafikler yalnızca CSV'den üretilir (README'de tek komut). |
| D9 | Hazır VRP/metaheuristik kütüphanesi **yok** (OR-Tools, PyVRP, HGS, vb.) | PDF Bölüm 7. ILP çözücü yalnızca tiny instance ground truth için. |
| D10 | Repo **private**, adı `medidrone-cvrp`, ders kodu/hoca adı/öğrenci no yok | Ödev çözümü aranabilir olmasın. Seed hesabı raporda yazılır, repoda ham numara tutulmaz. |

## 2. Repo yapısı

```
medidrone-cvrp/
├── ARCHITECTURE.md
├── README.md                 # her tablo/şekil için birebir komut
├── pyproject.toml / requirements.txt
├── docs/                     # ödev PDF'i
├── data/
│   ├── benchmarks/           # A-n32-k5.vrp, A-n45-k6.vrp, A-n60-k9.vrp, A-n80-k10.vrp (+ .sol BKS)
│   ├── tiny/                 # n=7,8,9 + exact optimum
│   └── medidrone/            # takım instance'ı (seed ile üretilir)
├── src/medidrone/
│   ├── instance.py           # Instance, TSPLIB/CVRPLIB parser, generator'lar
│   ├── solution.py           # cost(), is_feasible()/check(), format yardımcıları
│   ├── clarke_wright.py
│   ├── split.py              # Split DP: sert limit + cezalı K+2 varyant (njit sonra)
│   ├── ga.py                 # giant tour GA (njit çekirdek)
│   ├── tabu.py               # TS: hamleler, delta, tabu listesi (njit)
│   ├── exact.py              # tiny instance: brute force / DP
│   └── viz.py                # rota çizimi, Boğaz çizgisi, yakınsama
├── experiments/
│   ├── run_main.py           # 4 benchmark + takım instance, 10 seed
│   ├── run_tiny.py           # optimum'a ulaşma oranı
│   ├── run_sensitivity.py    # parametre çalışması
│   ├── run_scaling.py        # Görev 6: iterasyon süresi vs n, log-log
│   └── make_figures.py
├── results/                  # ham CSV'ler (git'te tutulur)
├── tests/
└── report/
```

Sorumluluk ayrımı PDF'in istediği şekilde: parsing/generation · temsil+değerlendirme · CW · GA · TS · deney scriptleri ayrı modüller.

## 3. Ortak arayüz (A ve B buna karşı yazar)

```python
@dataclass(frozen=True)
class Instance:
    name: str
    n: int                      # müşteri sayısı
    Q: int                      # kapasite
    K: int                      # filo büyüklüğü (en fazla K rota)
    demand: np.ndarray          # int64, uzunluk n+1, demand[0] = 0
    dist: np.ndarray            # float64, (n+1, n+1), simetrik, köşegen 0
    coords: np.ndarray          # float64, (n+1, 2)
    side: np.ndarray | None     # medidrone: 0=Avrupa, 1=Asya; benchmark'ta None
    bks: float | None           # benchmark BKS

Solution = list[list[int]]      # her rota: müşteri id'leri, depo yok

def cost(inst: Instance, sol: Solution) -> float
def check(inst: Instance, sol: Solution) -> list[str]   # boş liste = feasible
def load_vrp(path: str) -> Instance                      # nint dist
def make_medidrone(seed: int) -> Instance                # float dist + P
```

`check()` bağımsız doğrulayıcıdır: ① her müşteri tam bir kez, ② her rota yükü ≤ Q, ③ rota sayısı ≤ K, ④ maliyeti sıfırdan yeniden hesaplar. **CSV'ye yazılan her çözüm önce `check()`'ten geçer**; geçmezse koşu kaydedilmez, hata verir.

Algoritma imzaları:

```python
clarke_wright(inst) -> Solution
run_ga(inst, seed: int, time_limit: float, params: GAParams, trace: bool=False) -> Result
run_ts(inst, seed: int, time_limit: float, params: TSParams, init: Solution, trace: bool=False) -> Result
# Result: best_sol, best_cost, iters, elapsed, trace: list[(t, best_cost)] | None
```

## 4. Algoritma spesifikasyonları

### 4.1 Clarke–Wright
- Başlangıç: her müşteri için `0→i→0`. Tasarruf `s(i,j) = d(0,i)+d(0,j)−d(i,j)`, tüm çiftler azalan sırada.
- Birleştirme: i ve j ayrı rotaların **uç** noktalarıysa ve yük toplamı ≤ Q ise birleştir.
- K'yı aşarsa (CW K'dan fazla rota bırakabilir) → aşan rotalar için onarım adımı gerekir; TS bunu λ-ceza ile kabul eder, GA'ya zaten giant tour olarak girer. CW sonucu infeasible-K ise raporda not düşülür.
- Karmaşıklık: O(n² log n) (çift sayısı O(n²), sıralama baskın).

### 4.2 Split (cezalı, K+2 katman — bkz. D3)
- Giant tour `T[1..n]`. DAG düğümleri: `0..n` (pozisyon). `(i, j)` arkı = `T[i+1..j]` tek rota; geçerliyse `load ≤ Q`. Arc maliyeti: `d(0,T[i+1]) + Σ d(T[k],T[k+1]) + d(T[j],0)`, ardışık toplam kümülatif dizilerle O(1).
- Rekürrans: `V[k][j] = min_{i<j, load(i+1..j) ≤ Q} V[k-1][i] + cost(i,j)`, `V[0][0]=0`. Sert limit: cevap `min_{k≤K} V[k][n]` (`split`, bulunamazsa None). Cezalı: `R = K+2`, cevap `min_{k≤R} V[k][n] + P·max(0, k−K)` (`split_penalized`).
- Karmaşıklık: filosuz O(n·L) (iç döngü yük ≤ Q olunca erken kırılır, `L` ≤ rota başına max müşteri), en kötü O(n²). R katmanlı O(R·n·L), cezalı varyant R = K+2.
- Ceza P: GA'da ortalama rota maliyeti mertebesinde bir değer (sabit; tune edilecek parametre, raporlanır).
- Geri izleme için `pred[k][j]` saklanır.

### 4.3 GA
- Kromozom: n müşterinin permütasyonu (giant tour). Fitness: `split_penalized` fitness'ı (mesafe + P·fazla rota). En iyi birey K-feasible değilse çözüm raporlanmaz; elitist en iyi K-feasible birey ayrıca tutulur.
- Seçilim: ikili turnuva. Çaprazlama: OX. Mutasyon: swap/inversion/insertion (olasılık parametre).
- Yerine koyma: μ+λ benzeri, elitizm (en iyi k birey korunur), **kopya (aynı fitness/tour) reddedilir**.
- Başlangıç popülasyonu: rastgele permütasyonlar + CW çözümünün giant tour'a açılmış hâli (seed birey).
- Tune edilecekler: popülasyon boyutu, çaprazlama oranı, mutasyon oranı, elit sayısı.
- Opsiyonel (bonus): memetik — yavruya rota içi 2-opt.
- Bir nesil maliyeti: `P · (O((K+2)·n·L) Split + O(n) operatör)`; raporda türetilecek.

### 4.4 Tabu Search
- Başlangıç: CW. Hamleler (≥3, hedef 4): **relocate, swap, 2-opt (rota içi), 2-opt\***.
- **Delta O(1)**, örnek (relocate: `i`, `p→i→s` konumundan `a→b` arasına):
  `Δ = d(p,s) + d(a,i) + d(i,b) − d(p,i) − d(i,s) − d(a,b)`; yük farkı `±q_i` ile λ-ceza terimi güncellenir.
- Tabu listesi: **çıkarılan arklar** (veya hareket eden müşteri + yeni rota çifti — B karar verir, raporda yazılır). Tenure rastgele aralıkta `[tmin, tmax]`.
- Aday liste: her müşteri için en yakın `m` komşu (neighborhood size parametresi).
- Aspirasyon: tabu hamle, feasible yeni global en iyiyi veriyorsa serbest.
- Ceza: `f = cost + λ · overload`; λ adaptif (D4).
- Durma: wall-clock. Raporlanır: tenure, aday liste boyu, λ başlangıç/adaptasyon adımı.
- Bir iterasyon: O(|aday hamle|) delta + O(1)/O(rota uzunluğu) uygulama; tam yeniden değerlendirmeyle O(n) karşılaştırma Görev 6'da gösterilir.

## 5. Veri kuralları

### Benchmark (CVRPLIB Set A)
A-n32-k5, A-n45-k6, A-n60-k9, A-n80-k10. BKS'yi CVRPLIB'den **kendin doğrula** (aklımdaki: 784 / 944 / 1354 / 1763 — doğrulanmadan kullanılmaz). Parser'ı sıfırdan yaz. `nint(x) = int(x + 0.5)`.

### MediDrone takım instance'ı
- Seed = takım üyelerinin öğrenci numaralarının **son 4 hanelerinin toplamı** (hesap raporda; repoda ham numara yok).
- 1000×1000 kare, depo (500, 500). **Depo x=500 → Asya tarafı (x ≥ 500)**; bu yüzden Avrupa'daki her müşteri depoya P öder.
- n=100: 4–6 küme + ~%20 uniform. `q_i ~ U{1..30}`, `Q=100`, `K = ⌈Σq/Q⌉ + 1`.
- `d(i,j) = Euclid(i,j) + P·[side(i) ≠ side(j)]`, `P = 150`.
- Boğaz metrik kanıtı (Görev 1.4): `i,j` farklı tarafta ise `k` ikisinden birinin tarafında → `d(i,k)+d(k,j)` en az bir `P` içerir → `d'(i,k)+d'(k,j) ≥ d(i,j)+P = d'(i,j)`. Aynı taraftaysa LHS'te P yok, orijinal üçgen eşitsizliği yeterli.
- Not: `nint` üçgen eşitsizliğini küçük farklarla bozabilir; benchmark metrik varsayımı DP/Split için gerekli değil, yalnız CW'nin tasarruf mantığında kullanılır. Raporda belirtilir.

### Tiny
n = 7, 8, 9 (en az 3 instance). Kesin optimum: brute force / DP (set-partition + TSP DP) veya ILP (yalnızca burada izinli). GA ve TS 10 koşuda kaç kez optimuma ulaştı → tablo.

## 6. Deney protokolü

- 10 seed/instance/algoritma, seed'ler CSV'ye kaydedilir. Aynı bütçe (D7), donanım raporlanır.
- Paralel koşturma yalnız fiziksel çekirdek sayısı kadar; adalet için çekirdek aşırı abonelik yok.
- Raporlanan: best / mean / std / runtime / gap%. `Gap = 100·(Cost − BKS)/BKS`.
- Grafikler: yakınsama (≥1 orta instance, GA vs TS), takım instance rota haritası (rota başına renk, Boğaz çizgisi, kaç rota geçiyor), parametre duyarlılığı (≥1: tabu tenure vs gap veya mutasyon oranı vs çeşitlilik), Görev 6 log-log eğim.
- Bonus: Wilcoxon signed-rank (GA vs TS), memetik GA, yaklaşım algoritması paragrafı.

**CSV şeması** (`results/runs.csv`): `instance, algo, seed, params_id, cost, bks, gap_pct, time_s, iters, feasible, hardware`.

## 7. Roller

| Kişi | Alan | Dosyalar |
|---|---|---|
| **A** | Çekirdek + GA | `instance.py`, `solution.py`, `clarke_wright.py`, `split.py`, `ga.py`, `exact.py` (tiny) |
| **B** | Tabu Search | `tabu.py`, TS parametre çalışması |
| **C** | Teori + deney + rapor | M1, Görev 1, `viz.py`, `experiments/*`, rapor, slayt |

- Arayüz (Bölüm 3) ilk gün kilitlenir; B, A'nın çekirdeği gelene kadar `check/cost` için geçici stub'la çalışır.
- Haftalık 30 dk "birbirine anlat" oturumu: savunmada herkes her şeyi açıklayabilmeli (soru bireysel).
- Katkı tablosu (Ek A) ve AI kullanım beyanı (Ek B, 2–3 örnek prompt) baştan tutulur — son güne bırakılmaz.

## 8. Takvim

| Tarih | Hedef |
|---|---|
| 28–30 Kas | Arayüz kilidi · A: parser/evaluator/checker · C: M1 (teori taslağı, seed hesabı, instance grafiği) |
| 1–4 Ara | A: CW + Split + GA → **M2 demosu (A-n32-k5)** · B: TS (stub'la) · C: tiny + deney altyapısı |
| 5–8 Ara | B: TS tamam · A: GA tune · C: Görev 6 scriptleri |
| 9–11 Ara | Tam deney koşusu, parametre çalışması, grafikler (hata çıkarsa yeniden koşma payı) |
| 12–13 Ara | Rapor, slayt, README, Ek A/B · **13 Ara 23:59 teslim** |

## 9. Test ve doğrulama kuralları

- `check()` için birim testler: her müşteri eksik/çift, kapasite aşımı, K aşımı, yanlış maliyet.
- Split: bilinen giant tour'larda elle doğrulanmış çıktı; her kesim şeklini deneyen brute force ile karşılaştır (hem `split` hem `split_penalized`, `tests/test_split.py`); A-n45-k6 rastgele tour'larının sonlu fitness aldığını test et.
- Delta testi: rastgele çözüm + rastgele hamle için `delta == cost(yeni) − cost(eski)`.
- Tiny instance'larda GA/TS sonucu ≥ exact optimum (altına inemez; inerse bug).
- Veri sızıntısı / split uyarıları ML'e özgü; burada karşılığı: **tuning'i test seed'leriyle yapma**. Parametre ayarı için ayrı seed kümesi (örn. 1000+), final koşular farklı seed kümesi (örn. 1–10).

## 10. Açık maddeler

- [ ] BKS değerleri CVRPLIB'den doğrulanacak (A).
- [ ] TS tabu listesinin içeriği (ark / müşteri+rota) — B seçer, rapora yazar.
- [ ] CW'nin K'dan fazla rota bırakması durumunun işlenişi.
- [ ] Deney donanımı sabitlenecek (aynı makine).
