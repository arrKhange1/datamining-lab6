"""
Тематическая группировка роликов (как в лекции 6):
LDA на счётчиках + NMF на TF-IDF.
Текст = название + описание + транскрипт + объекты как «слова».
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import NMF, LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics import silhouette_score

from paths import DET_DIR, META_DIR, OUTPUT_DIR, TOPICS_DIR, TRANS_DIR, ensure_dirs
from preprocess_text import clean_text, tokenize

try:
    from gensim import corpora
    from gensim.models import CoherenceModel, LdaModel

    HAS_GENSIM = True
except ImportError:
    HAS_GENSIM = False


def build_document(video_id: str) -> dict:
    meta = json.loads((META_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    tr = json.loads((TRANS_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    det = json.loads((DET_DIR / f"{video_id}.json").read_text(encoding="utf-8"))

    # объекты как слова — чем чаще, тем сильнее (повторяем имя)
    obj_words = []
    for cls, cnt in (det.get("class_counts") or {}).items():
        obj_words.extend([cls] * min(int(cnt), 30))

    parts = [
        meta.get("title") or "",
        meta.get("description") or "",
        meta.get("note") or "",
        tr.get("transcript", {}).get("text") or "",
        " ".join(obj_words),
        " ".join(meta.get("tags") or []),
    ]
    raw = " ".join(parts)
    return {
        "id": video_id,
        "title": meta.get("title") or video_id,
        "note": meta.get("note") or "",
        "raw": raw,
        "clean": clean_text(raw),
        "empty_transcript": tr.get("transcript", {}).get("empty", False),
    }


def plot_top_words(model, feature_names, n_top_words, title, out_path):
    n_topics = model.components_.shape[0]
    n_cols = min(3, n_topics)
    n_rows = int(np.ceil(n_topics / n_cols))
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 3.5 * n_rows))
    axes = np.array(axes).reshape(-1)

    for topic_idx, topic in enumerate(model.components_):
        top_idx = topic.argsort()[: -n_top_words - 1 : -1]
        top_features = [feature_names[i] for i in top_idx]
        weights = topic[top_idx]
        ax = axes[topic_idx]
        ax.barh(top_features[::-1], weights[::-1], height=0.7)
        ax.set_title(f"Тема {topic_idx}")
    for j in range(n_topics, len(axes)):
        axes[j].axis("off")
    fig.suptitle(title)
    plt.tight_layout()
    fig.savefig(out_path, dpi=120, bbox_inches="tight")
    plt.close(fig)


def keywords(model, names, n=10):
    out = []
    for i, topic in enumerate(model.components_):
        idx = topic.argsort()[: -n - 1 : -1]
        out.append(
            {
                "topic": i,
                "words": [{"word": names[j], "weight": float(topic[j])} for j in idx],
            }
        )
    return out


def coherence_cv(docs_clean, k):
    if not HAS_GENSIM:
        return None
    tokenized = [tokenize(t) for t in docs_clean]
    tokenized = [t for t in tokenized if t]
    if len(tokenized) < 2:
        return None
    dictionary = corpora.Dictionary(tokenized)
    if len(dictionary) < 5:
        return None
    corpus = [dictionary.doc2bow(t) for t in tokenized]
    lda = LdaModel(
        corpus=corpus,
        id2word=dictionary,
        num_topics=k,
        random_state=42,
        passes=10,
    )
    cm = CoherenceModel(model=lda, texts=tokenized, dictionary=dictionary, coherence="c_v")
    return float(cm.get_coherence())


def fit_topics(n_topics=3, method="both"):
    ensure_dirs()
    ids = sorted(p.stem for p in META_DIR.glob("*.json"))
    docs = []
    for vid in ids:
        if not (TRANS_DIR / f"{vid}.json").exists():
            continue
        if not (DET_DIR / f"{vid}.json").exists():
            continue
        docs.append(build_document(vid))

    if len(docs) < 3:
        raise RuntimeError("нужно хотя бы 3 ролика с транскриптом и детекциями")

    texts = [d["clean"] or d["id"] for d in docs]
    n_topics = min(n_topics, len(docs))

    result = {"n_docs": len(docs), "n_topics": n_topics, "docs": [], "methods": {}}

    # --- NMF на TF-IDF (как в лекции) ---
    if method in ("nmf", "both"):
        tfidf = TfidfVectorizer(max_features=500, min_df=1, max_df=0.95)
        X = tfidf.fit_transform(texts)
        nmf = NMF(n_components=n_topics, random_state=42, init="nndsvda", max_iter=400)
        W = nmf.fit_transform(X)
        names = tfidf.get_feature_names_out()
        plot_top_words(
            nmf,
            names,
            8,
            "NMF: топ-слова тем",
            OUTPUT_DIR / "topics_nmf_top_words.png",
        )
        result["methods"]["nmf"] = {
            "keywords": keywords(nmf, names),
            "doc_topics": [
                {"id": d["id"], "weights": [round(float(x), 4) for x in row], "main": int(np.argmax(row))}
                for d, row in zip(docs, W)
            ],
        }

    # --- LDA на CountVectorizer ---
    if method in ("lda", "both"):
        count = CountVectorizer(max_features=500, min_df=1, max_df=0.95)
        Xc = count.fit_transform(texts)
        lda = LatentDirichletAllocation(
            n_components=n_topics,
            random_state=42,
            learning_method="batch",
            max_iter=30,
        )
        Wl = lda.fit_transform(Xc)
        names_l = count.get_feature_names_out()
        plot_top_words(
            lda,
            names_l,
            8,
            "LDA: топ-слова тем",
            OUTPUT_DIR / "topics_lda_top_words.png",
        )
        coh = coherence_cv(texts, n_topics)
        result["methods"]["lda"] = {
            "keywords": keywords(lda, names_l),
            "coherence_c_v": coh,
            "doc_topics": [
                {"id": d["id"], "weights": [round(float(x), 4) for x in row], "main": int(np.argmax(row))}
                for d, row in zip(docs, Wl)
            ],
        }

    # --- дополнительно KMeans по TF-IDF (слайд 19) ---
    tfidf2 = TfidfVectorizer(max_features=500, min_df=1, max_df=0.95)
    X2 = tfidf2.fit_transform(texts)
    k = min(n_topics, len(docs))
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = km.fit_predict(X2)
    sil = None
    if len(set(labels)) > 1 and len(docs) > k:
        sil = float(silhouette_score(X2, labels))
    result["kmeans"] = {
        "k": k,
        "silhouette": sil,
        "labels": [{"id": d["id"], "cluster": int(lab)} for d, lab in zip(docs, labels)],
    }

    for d, lab in zip(docs, labels):
        result["docs"].append(
            {
                "id": d["id"],
                "title": d["title"],
                "note": d["note"],
                "cluster": int(lab),
                "empty_transcript": d["empty_transcript"],
            }
        )

    out = TOPICS_DIR / "topics.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUTPUT_DIR / "topics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"topics saved: {out}, silhouette={sil}")
    return result


if __name__ == "__main__":
    fit_topics(n_topics=3, method="both")
