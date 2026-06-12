# STKI Berita — Flask App
Sistem Temu Kembali Informasi Berita Internasional  
**Kelompok 5** · TF-IDF · Cosine Similarity

---

## Cara Menjalankan Local

### 1. Install dependensi
```bash
pip install -r requirements.txt
```

### 2. Jalankan server
```bash
python app.py
```
Buka browser di **http://localhost:5000**

---
## Cara Menjalankan Online Via Vercel
Buka browser https://querystk-kel5.vercel.app/

## Struktur Project
```
kel5-SIA/
├── app.py                  ← Flask backend utama
├── requirements.txt
├── corpus/                 ← File Excel berita tersimpan di sini
├── pickle/                 ← Cache paper.pkl & processed_paper.pkl
├── static/
│   ├── css/style.css
│   └── js/main.js
└── templates/
    ├── base.html
    ├── index.html          ← Halaman pencarian
    ├── evaluasi.html       ← Halaman evaluasi P/R/F1/MAP
    └── corpus.html         ← Tampilan daftar dokumen
```

---

## Fitur

| Fitur | Keterangan |
|---|---|
| 🔍 **Pencarian** | TF-IDF + Cosine Similarity, paginasi 10 per halaman |
| 📊 **Evaluasi** | Precision, Recall, F1, MAP dengan grafik interaktif |
| ☰ **Korpus** | Lihat semua dokumen yang tersimpan |

---

## API Endpoints

| Method | Path | Keterangan |
|---|---|---|
| GET | `/` | Halaman utama |
| GET | `/api/search?q=&page=` | Pencarian |
| POST | `/api/evaluate` | Hitung evaluasi |
| GET | `/corpus` | Lihat daftar dokumen |
| GET | `/evaluasi` | Halaman evaluasi |
