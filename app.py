# =============================================================
# SISTEM TEMU KEMBALI INFORMASI BERITA INTERNASIONAL
# Flask Web Application
# Kelompok 5
# =============================================================

import os
import math
import string
import pickle
import time
import json

import requests
import pandas as pd
from bs4 import BeautifulSoup
from flask import Flask, render_template, request, jsonify, send_file
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

app = Flask(__name__)

# ── Paths ──────────────────────────────────────────────────────
BASE_PATH   = os.path.dirname(os.path.abspath(__file__))
CORPUS_PATH = os.path.join(BASE_PATH, "corpus")
PICKLE_PATH = os.path.join(BASE_PATH, "pickle")
os.makedirs(CORPUS_PATH, exist_ok=True)
os.makedirs(PICKLE_PATH, exist_ok=True)

# ── Sastrawi init ──────────────────────────────────────────────
stopword  = StopWordRemoverFactory().create_stop_word_remover()
stemmer   = StemmerFactory().create_stemmer()
PUNCT_MAP = dict((ord(c), None) for c in string.punctuation)

# ── Global state ───────────────────────────────────────────────
paper           = []
processed_paper = []


def _load_pickle():
    global paper, processed_paper
    p_path  = os.path.join(PICKLE_PATH, "paper.pkl")
    pp_path = os.path.join(PICKLE_PATH, "processed_paper.pkl")
    if os.path.exists(p_path) and os.path.exists(pp_path):
        with open(p_path,  "rb") as f: paper           = pickle.load(f)
        with open(pp_path, "rb") as f: processed_paper = pickle.load(f)
        return True
    return False


_load_pickle()   # try to load on startup


# ==============================================================
# PREPROCESSING
# ==============================================================

def preprocess(text: str) -> str:
    """Lowercase → hapus tanda baca → hapus stopword → stemming."""
    text = str(text).lower().translate(PUNCT_MAP)
    text = stopword.remove(text)
    return " ".join(stemmer.stem(w) for w in text.split())


# ==============================================================
# SCRAPING
# ==============================================================

def scrape_berita(urls: list) -> tuple:
    titles, dates, contents = [], [], []
    for url in urls:
        try:
            soup = BeautifulSoup(requests.get(url, timeout=10).text, "html.parser")
            titles.append(soup.find("h1", class_="detail__title").text.strip())
            dates.append(soup.find("div", class_="detail__date").text.strip())
            body = soup.select_one("div.detail__body-text")
            contents.append(" ".join(p.text.strip() for p in body.find_all("p")))
        except Exception as e:
            titles.append("error")
            dates.append("error")
            contents.append("error")
        time.sleep(0.5)
    return titles, dates, contents


# ==============================================================
# PENCARIAN
# ==============================================================

def cari(query_raw: str) -> list:
    """Kembalikan [(idx_dokumen_1based, skor)] diurutkan menurun."""
    if not processed_paper:
        return []
    q   = preprocess(query_raw)
    mat = TfidfVectorizer(use_idf=True).fit_transform([q] + processed_paper)
    skor = cosine_similarity(mat, mat[0]).flatten()
    hasil = sorted(
        [(i, float(skor[i])) for i in range(1, len(skor)) if skor[i] > 0],
        key=lambda x: x[1],
        reverse=True,
    )
    return hasil


# ==============================================================
# EVALUASI
# ==============================================================

def precision_score(retrieved, relevant_set):
    if not retrieved: return 0.0
    return sum(1 for d in retrieved if d in relevant_set) / len(retrieved)

def recall_score(retrieved, relevant_set):
    if not relevant_set: return 0.0
    return sum(1 for d in retrieved if d in relevant_set) / len(relevant_set)

def f1_score(p, r):
    if p + r == 0: return 0.0
    return 2 * p * r / (p + r)

def average_precision(retrieved, relevant_set):
    if not relevant_set: return 0.0
    hits, sum_p = 0, 0.0
    for rank, doc in enumerate(retrieved, start=1):
        if doc in relevant_set:
            hits += 1
            sum_p += hits / rank
    return sum_p / len(relevant_set)

def hitung_evaluasi(ground_truth_dict: dict) -> tuple:
    results = []
    for query, relevan_list in ground_truth_dict.items():
        relevant_set = set(relevan_list)
        hasil        = cari(query)
        retrieved    = [idx_mat for idx_mat, _ in hasil]
        P   = precision_score(retrieved, relevant_set)
        R   = recall_score(retrieved, relevant_set)
        F1  = f1_score(P, R)
        AP  = average_precision(retrieved, relevant_set)
        tp  = [d for d in retrieved if d in relevant_set]
        fp  = [d for d in retrieved if d not in relevant_set]
        fn  = [d for d in relevan_list if d not in retrieved]
        results.append({
            "Query"        : query,
            "Total Relevan": len(relevan_list),
            "Total Tampil" : len(retrieved),
            "TP"           : len(tp),
            "FP"           : len(fp),
            "FN"           : len(fn),
            "Precision"    : round(P,  4),
            "Recall"       : round(R,  4),
            "F1"           : round(F1, 4),
            "AP"           : round(AP, 4),
        })
    map_score = round(sum(r["AP"] for r in results) / len(results), 4) if results else 0.0
    return results, map_score


# ==============================================================
# ROUTES
# ==============================================================

@app.route("/")
def index():
    return render_template("index.html",
                           corpus_size=len(paper),
                           has_corpus=bool(paper))


@app.route("/api/search")
def api_search():
    query    = request.args.get("q", "").strip()
    page     = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    if not query:
        return jsonify({"error": "Query kosong"}), 400
    if not paper:
        return jsonify({"error": "Korpus belum dimuat. Upload file Excel terlebih dahulu."}), 400

    hasil = cari(query)
    total = len(hasil)
    total_pages = max(1, math.ceil(total / per_page))
    awal  = (page - 1) * per_page
    akhir = min(awal + per_page, total)

    items = []
    for rank, (idx_mat, skor) in enumerate(hasil[awal:akhir], awal + 1):
        idx = idx_mat - 1
        items.append({
            "rank"  : rank,
            "doc_id": idx_mat,
            "score" : round(skor, 4),
            "url"   : str(paper[idx][1]),
            "judul" : str(paper[idx][2]),
            "tanggal": str(paper[idx][3]),
            "isi"   : str(paper[idx][4])[:500] + "…",
        })

    return jsonify({
        "query"      : query,
        "total"      : total,
        "page"       : page,
        "total_pages": total_pages,
        "results"    : items,
    })


@app.route("/api/upload", methods=["POST"])
def api_upload():
    global paper, processed_paper
    if "file" not in request.files:
        return jsonify({"error": "Tidak ada file"}), 400

    f = request.files["file"]
    if not f.filename.endswith(".xlsx"):
        return jsonify({"error": "Hanya file .xlsx yang didukung"}), 400

    save_path = os.path.join(CORPUS_PATH, "detik_50_berita.xlsx")
    f.save(save_path)

    try:
        df = pd.read_excel(save_path)
        paper = df.tail(50).values.tolist()

        processed_paper = []
        for row in paper:
            processed_paper.append(preprocess(str(row[4])))

        with open(os.path.join(PICKLE_PATH, "paper.pkl"),           "wb") as fh: pickle.dump(paper, fh)
        with open(os.path.join(PICKLE_PATH, "processed_paper.pkl"), "wb") as fh: pickle.dump(processed_paper, fh)

        return jsonify({"message": f"Berhasil memuat {len(paper)} dokumen", "count": len(paper)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/scrape", methods=["POST"])
def api_scrape():
    global paper, processed_paper
    data = request.get_json()
    urls = data.get("urls", [])
    if not urls:
        return jsonify({"error": "Tidak ada URL"}), 400

    titles, dates, contents = scrape_berita(urls)
    rows = [[i+1, urls[i], titles[i], dates[i], contents[i]] for i in range(len(urls))]
    paper = rows

    save_path = os.path.join(CORPUS_PATH, "detik_50_berita.xlsx")
    pd.DataFrame(paper, columns=["No","URL","Judul","Tanggal","Isi"]).to_excel(save_path, index=False)

    processed_paper = [preprocess(str(r[4])) for r in paper]
    with open(os.path.join(PICKLE_PATH, "paper.pkl"),           "wb") as fh: pickle.dump(paper, fh)
    with open(os.path.join(PICKLE_PATH, "processed_paper.pkl"), "wb") as fh: pickle.dump(processed_paper, fh)

    return jsonify({"message": f"Berhasil scraping {len(paper)} artikel", "count": len(paper)})


@app.route("/api/evaluate", methods=["POST"])
def api_evaluate():
    data         = request.get_json()
    ground_truth = data.get("ground_truth", {})
    # convert string keys with list values
    gt = {k: [int(x) for x in v] for k, v in ground_truth.items()}
    if not gt:
        return jsonify({"error": "Ground truth kosong"}), 400
    if not paper:
        return jsonify({"error": "Korpus belum dimuat"}), 400

    results, map_score = hitung_evaluasi(gt)
    return jsonify({"results": results, "map": map_score})


@app.route("/api/download_excel")
def api_download_excel():
    query = request.args.get("q", "hasil")
    if not paper:
        return jsonify({"error": "Korpus kosong"}), 400

    hasil = cari(query)
    rows  = [
        [idx_mat, query, paper[idx_mat-1][1], paper[idx_mat-1][2],
         paper[idx_mat-1][3], paper[idx_mat-1][4], skor]
        for idx_mat, skor in hasil
    ]
    path = os.path.join(CORPUS_PATH, f"hasil_{query}.xlsx")
    pd.DataFrame(rows, columns=["Dokumen","Query","URL","Judul","Tanggal","Isi","Score"]).to_excel(path, index=False)
    return send_file(path, as_attachment=True)


@app.route("/evaluasi")
def halaman_evaluasi():
    return render_template("evaluasi.html", corpus_size=len(paper), has_corpus=bool(paper))


@app.route("/corpus")
def halaman_corpus():
    docs = []
    for i, row in enumerate(paper):
        docs.append({
            "no"     : i + 1,
            "url"    : str(row[1]),
            "judul"  : str(row[2]),
            "tanggal": str(row[3]),
            "isi"    : str(row[4])[:200] + "…",
        })
    return render_template("corpus.html", docs=docs, corpus_size=len(paper))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
