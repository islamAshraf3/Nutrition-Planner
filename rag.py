import os
import pickle
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

INDEX_PATH = "food_index.faiss"
META_PATH  = "food_index_meta.pkl"

# Keywords that disqualify a food based on diet type
DIET_EXCLUDE = {
    "vegetarian": ["chicken","turkey","beef","pork","fish","tuna","salmon","shrimp","lamb","veal","duck","bacon","ham","sausage"],
    "vegan":      ["chicken","turkey","beef","pork","fish","tuna","salmon","shrimp","lamb","veal","duck","bacon","ham","sausage",
                   "egg","milk","cheese","yogurt","butter","cream","whey"],
    "keto":       ["rice","bread","pasta","oats","potato","sugar","flour","corn","banana","apple","orange","grape","honey"],
    "low_carb":   ["rice","bread","pasta","oats","potato","sugar","flour","corn"],
}

JUNK = [
    # Infant / medical
    "baby", "infant", "formula", "toddler",
    # Pure sugar / candy
    "candies", "candy", "gum,",
    # Fast food chains (USDA names them as "Mcdonald's, ...")
    "mcdonald", "burger king", "wendy", "pizza hut", "taco bell",
    "dairy queen", "kfc,", "arby", "domino", "subway,",
    # USDA category prefixes for restaurant / institutional food
    "restaurant,", "fast foods,", "school lunch,", "school lunch ",
    # Snack / junk food categories
    "snacks,", "cake,", "cakes,", "cookies,", "crackers,",
    "popcorn", "pork rind",
    # Dry mixes and instant
    "dry mix", "instant,",
]

_model: SentenceTransformer | None = None

def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        print("Loading embedding model (first run)...")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def _df_to_records(df) -> list[dict]:
    records = []
    for _, row in df.iterrows():
        records.append({
            "food_name": row["food_name"],
            "calories":  float(row["calories"]),
            "protein":   float(row["protein"]),
            "fat":       float(row["fat"]),
            "carbs":     float(row["carbs"]),
            # The text that gets embedded — rich enough to capture nutritional context
            "text": (
                f"{row['food_name']} | "
                f"{row['calories']:.0f} kcal | "
                f"protein {row['protein']:.1f}g | "
                f"fat {row['fat']:.1f}g | "
                f"carbs {row['carbs']:.1f}g"
            ),
        })
    return records


def _embed(texts: list[str], model: SentenceTransformer) -> np.ndarray:
    emb = model.encode(texts, batch_size=256, show_progress_bar=True, convert_to_numpy=True)
    # Normalize for cosine similarity via inner product
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    return (emb / norms).astype(np.float32)


def build_index(df) -> tuple:
    print("Building RAG food index (this runs once, then cached)...")
    model   = _get_model()
    records = _df_to_records(df)
    emb     = _embed([r["text"] for r in records], model)

    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)

    faiss.write_index(index, INDEX_PATH)
    with open(META_PATH, "wb") as f:
        pickle.dump(records, f)

    print(f"Index saved — {len(records)} foods indexed")
    return index, records


def load_index() -> tuple:
    print("Loading RAG index from cache...")
    index = faiss.read_index(INDEX_PATH)
    with open(META_PATH, "rb") as f:
        records = pickle.load(f)
    return index, records


def get_or_build_index(df) -> tuple:
    if os.path.exists(INDEX_PATH) and os.path.exists(META_PATH):
        return load_index()
    return build_index(df)


class FoodRetriever:
    def __init__(self, index, records: list[dict]):
        self.index   = index
        self.records = records
        self.model   = _get_model()

    def retrieve(self, query: str, k: int = 20, diet_type: str = "balanced") -> list[dict]:
        emb = self.model.encode([query], convert_to_numpy=True)
        emb = (emb / np.linalg.norm(emb, axis=1, keepdims=True)).astype(np.float32)

        # Over-fetch so we have room to filter
        _, indices = self.index.search(emb, k * 5)

        exclude = DIET_EXCLUDE.get(diet_type, [])
        results = []
        for idx in indices[0]:
            if idx < 0 or idx >= len(self.records):
                continue
            rec  = self.records[idx]
            name = rec["food_name"]
            if any(j in name for j in JUNK):
                continue
            if any(ex in name for ex in exclude):
                continue
            results.append(rec)
            if len(results) >= k:
                break

        return results
