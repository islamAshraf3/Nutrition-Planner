# 🥗 NutriPlan — AI Nutrition Planner

An AI-powered personalized daily meal planner that generates accurate, macro-balanced meal plans from a real food database — not LLM guesses.

### Input — Describe Yourself
![Describe Yourself](img/Capture.PNG)

### Input — Manual Entry
![Manual Entry](img/Capture4.PNG)

### Input — InBody Scan
![InBody Scan](img/Capture5.PNG)

### Daily Targets vs Planned
![Daily Targets](img/Capture1.PNG)

### Meal Plan
![Meal Plan](img/Capture2.PNG)

### Food Swap
![Food Swap](img/Capture3.PNG)

---

## How It Works

1. **You describe yourself** — age, weight, height, activity level, goal (via text, InBody scan, or form)
2. **Targets are calculated** — BMR → TDEE → daily calories using the Mifflin-St Jeor formula
3. **Foods are retrieved via RAG** — meal-specific semantic queries fetch real USDA foods from a FAISS vector index
4. **Meals are assembled algorithmically** — one protein source, one carb source, one fat source per meal, all scaled to hit macro targets
5. **A calorie-neutral rebalancing pass** corrects any residual macro drift (protein ↔ carbs swap)
6. **You can swap any food** — say "no salmon" and semantic search finds a nutritionally equivalent replacement

---

## Features

- **Three input modes** — natural language, InBody scan photo (vision LLM extracts metrics), manual form
- **Deterministic nutrition math** — Mifflin-St Jeor formula, same input always gives same calorie target
- **RAG pipeline** — 7,756 USDA SR Legacy foods embedded with `sentence-transformers` + FAISS; the LLM never invents a food
- **Macro-aware food selection** — algorithmic selection targets protein, carb, and fat goals independently
- **Calorie accuracy** — per-meal scaling + global re-scale ensures planned ≈ goal calories
- **Semantic food swap** — nutrition-profile-based search, not name-based (avoids returning the same food)
- **Diet type support** — balanced, vegetarian, vegan, keto, low-carb
- **Modern UI** — Next.js 14 + HeroUI, responsive, clean

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14 (App Router) + HeroUI + Tailwind CSS |
| Backend | FastAPI + Uvicorn |
| LLM | Groq API — Llama 3.1-8b-instant (profile parsing, explanations, vision) |
| RAG | FAISS + `sentence-transformers` (all-MiniLM-L6-v2) |
| Food data | USDA Food Data Central — SR Legacy (7,756 foods) |
| Language | Python 3.10+ / TypeScript |

---

## Project Structure

```
nutriplan/
├── api.py               # FastAPI server — all HTTP endpoints
├── app.py               # Business logic: profile parsing, nutrition math, meal generation
├── rag.py               # FAISS index builder and FoodRetriever
├── pipeline.py          # Standalone CLI pipeline (reference / experimentation)
│
├── frontend/            # Next.js + HeroUI application
│   ├── app/             # Pages, layout, providers
│   ├── components/      # Navbar, ProfileTabs, MealCard, MacroSummary, FoodSwap
│   └── lib/             # API client (api.ts) and TypeScript types (types.ts)
│
├── img/                 # App screenshots
├── docs/                # Project report and presentation slides
│
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variable template
└── .gitignore
```

---

## Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- A free [Groq API key](https://console.groq.com)

### 1. Clone

```bash
git clone https://github.com/YOUR_USERNAME/nutriplan.git
cd nutriplan
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:
```
GROQ_API_KEY=your_groq_api_key_here
USDA_API_KEY=DEMO_KEY
```

### 4. Download the USDA food database

The CSV files are not included in the repo (~38 MB). Download the **SR Legacy** dataset:

1. Go to [fdc.nal.usda.gov/download-foods.html](https://fdc.nal.usda.gov/download-foods.html)
2. Download **"SR Legacy"** → extract the zip
3. Place the folder so it looks like:

```
FoodData_Central_sr_legacy_food_csv_2018-04/
  food.csv
  food_nutrient.csv
  nutrient.csv
  ... (other CSVs)
```

### 5. Run the backend

```bash
python api.py
```

On **first run**, the app builds a FAISS vector index over all 7,756 foods (~3 minutes). This is cached to `food_index.faiss` — subsequent starts are instant.

The API will be available at `http://localhost:8000`.

### 6. Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:3000`**.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/plan/text` | Generate plan from natural language description |
| `POST` | `/api/plan/form` | Generate plan from structured form data |
| `POST` | `/api/plan/inbody` | Generate plan from InBody scan image upload |
| `POST` | `/api/swap` | Swap a disliked food with a nutritionally similar alternative |

---

## Architecture Notes

### RAG Pipeline

The USDA SR Legacy database is embedded at startup using `sentence-transformers/all-MiniLM-L6-v2`. Each food record is stored as a text chunk:

```
"chicken breast, roasted | 165 kcal | protein 31.0g | fat 3.6g | carbs 0.0g"
```

At meal-planning time, **three targeted queries** are run per meal slot:

- `"whole egg yogurt cheese dairy breakfast"` — protein sources with fat
- `"oats banana sweet potato bread grain breakfast"` — carb sources
- `"breakfast balanced whole food vegetable"` — general variety

This guarantees the LLM candidate pool always includes diverse macro types, not just the top-ranked protein foods.

### Macro Balancing

Food selection is **fully algorithmic** — no LLM involved:

1. Pick protein food → scale grams to hit `meal_prot` target
2. Pick carb food → scale grams to hit `meal_carbs` target
3. Pick fat/filler food → fill remaining calories
4. Per-meal calorie scaling normalizes each meal to its calorie allocation
5. Global re-scale closes the final gap to the daily calorie goal
6. Calorie-neutral macro rebalancing: if protein is over target, reduces protein food portions and reallocates those calories as extra carb food portions (protein and carbs are both 4 kcal/g)

### Food Swap

The swap query is **nutrition-profile-based**, not name-based:

```python
query = f"{per100_cal:.0f} calorie {per100_prot:.0f}g protein {per100_fat:.0f}g fat food"
```

Searching by nutrient profile (not by food name) returns foods in different categories with matching macros, so saying "no salmon" returns chicken or beef — not other fish.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | Yes | API key from [console.groq.com](https://console.groq.com) |
| `USDA_API_KEY` | No | USDA FDC API key (defaults to `DEMO_KEY` with rate limits) |

---

## License

MIT
