# Project Brief — indonesia-asean-ev-expansion

**Tanggal:** 2026-12-05
**Status:** Final (2026-12-06)

> Perusahaan di dokumen ini (PT Arunika Motor Indonesia) **fiktif**, dibuat untuk project portofolio.
> Data: [Ember — Monthly EV Sales Data](https://ember-energy.org/data/monthly-ev-sales-data) (CC BY 4.0).

---

## 1. Ringkasan dalam 2 kalimat

Sebuah merek mobil listrik di Indonesia harus memilih: memakai budget 2027–2028 untuk memperkuat pasar Indonesia, atau untuk masuk ke satu negara ASEAN lain. Project ini membandingkan kondisi pasar, perkiraan pasar 1–2 tahun ke depan, dan sisa pasar yang masih bisa direbut di lima negara, lalu menggabungkannya jadi satu ranking untuk menjawab "bertahan atau ekspansi, dan ke mana".

## 2. Latar belakang

PT Arunika Motor Indonesia menjual mobil listrik murni (BEV) di Indonesia sejak 2024. Pasar EV di Asia Tenggara tumbuh cepat, tetapi kecepatannya sangat berbeda antarnegara: ada yang pangsa EV-nya sudah lebih dari separuh, ada yang baru sekitar 8%.

Direksi akan menetapkan arah investasi pasar 2027–2028 pada rapat kuartal depan. Budget-nya hanya cukup untuk **satu** arah, sehingga salah pilih berisiko ganda. Kalau ekspansi ke pasar yang ternyata jenuh atau kecil, investasinya tidak kembali. Kalau bertahan padahal ada pasar yang lebih menjanjikan, kesempatan masuk lebih awal hilang dan direbut pesaing.

Head of Strategy meminta tim Strategy & Planning (Data Analyst) menyiapkan rekomendasi berbasis data yang bisa dibawa langsung ke direksi.

## 3. Tujuan dan keputusan yang didukung

**Keputusan:** ke mana budget investasi pasar 2027–2028 dialokasikan?

| Pilihan | Artinya |
|---|---|
| Memperkuat Indonesia | Menambah dealer, stok, dan marketing di pasar sendiri |
| Ekspansi ke Thailand / Viet Nam / Malaysia / Singapore | Masuk ke **satu** negara baru |

**Jawaban akhir yang dijanjikan:** satu rekomendasi yang jelas ("fokus Indonesia" atau "ekspansi ke negara X"), disertai 3 alasan utama, angka kunci, risiko, dan seberapa kuat rekomendasi itu kalau asumsi penilaiannya diubah.

## 4. Pertanyaan bisnis

| # | Pertanyaan | Kenapa penting untuk keputusan |
|---|---|---|
| P1 | Seberapa besar dan seberapa cepat pasar EV tiap negara tumbuh saat ini? | Titik awal: siapa yang sudah besar, siapa yang sedang ngebut |
| P2 | Berapa perkiraan pasar EV tiap negara 12–24 bulan ke depan, dan seberapa yakin kita? | Investasi 2027–2028 harus melihat pasar saat itu, bukan pasar hari ini |
| P3 | Tiap negara ada di tahap adopsi mana: masih awal, sedang melonjak, atau mulai jenuh? | Masuk saat pasar sedang melonjak biasanya lebih menguntungkan daripada saat sudah jenuh |
| P4 | Setelah semua digabung, mana yang paling menarik, dan apakah jawabannya tetap sama kalau bobot penilaian diubah? | Inilah jawaban untuk direksi. Uji sensitivitas menunjukkan apakah rekomendasinya kokoh atau mudah berubah |
| P5 | Berapa banyak mobil non-EV yang masih terjual tiap tahun (headroom)? | Pangsa EV tinggi belum tentu bagus, karena sisa pasar yang bisa direbut mungkin sudah kecil |

**Cara semuanya menyatu:** P1, P2, P3, dan P5 masing-masing menjadi satu kriteria penilaian. Di P4, kriteria itu dinormalisasi, diberi bobot, dan dijumlahkan menjadi skor prioritas per negara. Setelah itu ranking-nya diuji dengan mengubah bobot berkali-kali.

```
P1 kondisi sekarang ─┐
P2 forecast        ──┤
P3 tahap adopsi    ──┼──→ P4 skor → ranking → uji sensitivitas → REKOMENDASI
P5 headroom        ──┘
```

## 5. Data

- **Sumber:** Ember Monthly EV Sales Data, diunduh 2026-11-30. Lisensi CC BY 4.0, sehingga "Data: Ember" beserta link wajib dicantumkan di semua output.
- **Isi:** registrasi mobil baru per negara × bulan × jenis penggerak (BEV, PHEV, hybrid, bensin, diesel, dll.). Ada 61 area dan 47.014 baris.
- **Cakupan untuk keputusan:** 5 negara ASEAN yang tersedia di data, yaitu Indonesia, Thailand, Viet Nam, Malaysia, dan Singapore.
- **Cakupan untuk model:** semua negara dengan data bulanan (sekitar 57 negara), supaya model bisa belajar pola adopsi dari banyak negara.

**Keterbatasan data paling penting:**
1. **Panjang data tidak sama.** Indonesia punya data sejak 2010, sedangkan Singapore dan Viet Nam baru sejak 2023 (sekitar 45 bulan).
2. **Bulan terakhir berbeda.** Thailand dan Viet Nam sampai Sep 2026, yang lain Okt 2026. Perbandingan memakai "12 bulan terakhir masing-masing negara".
3. **Registrasi tidak sama dengan penjualan pabrik.** Angka Ember bisa berbeda dengan data asosiasi industri seperti Gaikindo.

## 6. Pendekatan (ringkas)

1. **Siapkan data.** CSV dimasukkan ke database DuckDB (kompatibel PostgreSQL; rencana awal memakai PostgreSQL) apa adanya, lalu dibersihkan: data kuartalan dibuang dan baris total dipisahkan supaya tidak terhitung dua kali.
2. **Potret pasar hari ini (P1, P5).** Hitung pangsa EV, pertumbuhan, dan sisa pasar non-EV per negara dengan SQL.
3. **Perkirakan masa depan (P2).** Satu model machine learning (XGBoost) dilatih dengan data puluhan negara. Ibaratnya, model belajar dari pengalaman banyak negara karena data beberapa negara ASEAN masih terlalu pendek untuk dipelajari sendiri. Model harus lebih akurat dari tebakan sederhana (*baseline*: "bulan depan sama seperti bulan yang sama tahun lalu"). Kalau tidak bisa mengalahkan tebakan sederhana, model itu tidak berguna. Setiap perkiraan diberi rentang ketidakpastian.
4. **Tentukan tahap adopsi (P3).** Negara-negara dikelompokkan otomatis (*clustering*) berdasarkan kemiripan pola adopsinya, lalu tiap kelompok diberi nama seperti "masih awal", "sedang melonjak", atau "mulai jenuh".
5. **Gabungkan dan uji (P4).** Semua kriteria digabung jadi skor. Bobotnya lalu diubah ribuan kali untuk melihat seberapa sering tiap negara menjadi peringkat 1.

## 7. Ruang lingkup

**Dikerjakan:**
- Perbandingan 5 negara ASEAN: kondisi saat ini, forecast 12–24 bulan, tahap adopsi, dan headroom.
- Skor prioritas dengan uji sensitivitas, lalu satu rekomendasi.

**Tidak dikerjakan (dan alasannya):**
- Harga, merek/model, dan data Gaikindo: tidak ada di data Ember, dan akan membuat project melebar.
- Kebijakan insentif dan infrastruktur charging: penting, tapi butuh data lain. Dicatat sebagai ide lanjutan.
- Perbandingan BEV vs PHEV: data PHEV Malaysia dan Viet Nam tidak tersedia.
- Dampak minyak dan listrik: tidak membantu keputusan investasi pasar.
- Prediksi "kapan pangsa EV tembus 50%": sudah dicoba dan hasilnya tidak stabil, karena jawabannya berubah drastis kalau data beberapa bulan terakhir dibuang.

## 8. Deliverable

| Deliverable | Untuk siapa | Isi singkat |
|---|---|---|
| Executive summary (1 halaman) | Atasan dan direksi | Rekomendasi, 3 alasan, risiko, angka kunci |
| Dashboard Power BI (3 halaman) | Atasan | Kondisi pasar, forecast, skor dan ranking |
| Slide (8–10 slide) | Rapat direksi | Masalah → temuan → rekomendasi |
| Repo GitHub + README | Tim data dan recruiter | Kode, notebook, metodologi, limitations |

## 9. Risiko dan keterbatasan

| Risiko | Cara mengurangi |
|---|---|
| Forecast Singapore dan Viet Nam kurang pasti karena datanya pendek | Pakai global model; tampilkan rentang ketidakpastian; jadikan lebar rentang itu sebagai kriteria risiko di skor |
| Bobot skor bersifat subjektif | Uji sensitivitas dengan ribuan kombinasi bobot; alasan bobot awal dicatat |
| Faktor penting di luar data (kebijakan, charging, daya beli, persaingan) | Disebutkan terang-terangan di limitations; rekomendasi diposisikan sebagai "berdasarkan dinamika pasar" |
| Pola negara lain belum tentu diikuti negara ASEAN | Model dievaluasi khusus pada data negara ASEAN, bukan hanya rata-rata semua negara |
| Data Ember bisa direvisi | Tanggal unduh selalu dicatat |

## 10. Kriteria sukses

- Model forecast **lebih akurat dari baseline untuk kelima negara ASEAN**, diukur dengan backtest.
- Tiap negara ASEAN punya **label tahap adopsi** yang bisa dijelaskan dengan bahasa awam.
- Ranking diuji sensitivitasnya, dan seberapa kokoh rekomendasinya dinyatakan dengan jelas, misalnya "negara X peringkat 1 di N% skenario bobot".
- Orang awam bisa memahami rekomendasinya dalam **2 menit** membaca executive summary.
