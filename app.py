import os
import re
import json
import base64
import requests
import pandas as pd
from groq import Groq
from dataclasses import dataclass, field
from typing import Optional
from dotenv import load_dotenv
from rag import FoodRetriever, get_or_build_index

load_dotenv()

GROQ_API_KEY  = os.environ["GROQ_API_KEY"]
USDA_API_KEY  = os.environ.get("USDA_API_KEY", "DEMO_KEY")
DATA_DIR      = "FoodData_Central_sr_legacy_food_csv_2018-04"
VISION_MODEL  = "meta-llama/llama-4-scout-17b-16e-instruct"
KEY_NUTRIENTS = {1003: "protein", 1004: "fat", 1005: "carbs", 1008: "calories"}
MEAL_SPLITS   = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.30, "snack": 0.10}

client = Groq(api_key=GROQ_API_KEY)

MODELS = {
    "M1 - Consistent": {"model": "llama-3.1-8b-instant", "temp": 0.0},
    "M2 - Balanced":   {"model": "llama-3.1-8b-instant", "temp": 0.4},
    "M3 - Creative":   {"model": "llama-3.1-8b-instant", "temp": 0.9},
}

VALID_SEXES           = {"male", "female"}
VALID_ACTIVITY_LEVELS = {"sedentary", "light", "moderate", "active"}
VALID_GOALS           = {"weight_loss", "maintenance", "muscle_gain"}
VALID_DIET_TYPES      = {"balanced", "vegetarian", "vegan", "keto", "low_carb"}

ACTIVITY_NORM_MAP = {
    "none":"sedentary","no exercise":"sedentary","desk job":"sedentary","inactive":"sedentary",
    "light":"light","walks":"light","walking":"light","1x week":"light","1-2x week":"light",
    "moderate":"moderate","gym 3x":"moderate","gym 3x/week":"moderate","3x week":"moderate",
    "3-4x week":"moderate","sometimes":"moderate","regular":"moderate",
    "active":"active","very active":"active","daily":"active","5x week":"active",
    "5-6x week":"active","athlete":"active","intense":"active",
}
GOAL_NORM_MAP = {
    "lose weight":"weight_loss","lose fat":"weight_loss","cut":"weight_loss","cutting":"weight_loss",
    "slim down":"weight_loss","fat loss":"weight_loss","shred":"weight_loss",
    "get shredded":"weight_loss","calorie deficit":"weight_loss",
    "maintain":"maintenance","maintain weight":"maintenance","stay same":"maintenance",
    "keep weight":"maintenance","healthy":"maintenance",
    "gain muscle":"muscle_gain","build muscle":"muscle_gain","bulk":"muscle_gain",
    "bulking":"muscle_gain","gain mass":"muscle_gain","get bigger":"muscle_gain",
    "hypertrophy":"muscle_gain",
}
DIET_NORM_MAP = {
    "balanced":"balanced","normal":"balanced","everything":"balanced","omnivore":"balanced",
    "vegetarian":"vegetarian","veg":"vegetarian","no meat":"vegetarian",
    "vegan":"vegan","plant based":"vegan","plant-based":"vegan",
    "keto":"keto","ketogenic":"keto",
    "low carb":"low_carb","low-carb":"low_carb","low carbohydrate":"low_carb",
}

@dataclass
class UserProfile:
    age: int; sex: str; height_cm: float; weight_kg: float
    activity_level: str; goal: str
    medical_conditions: list = field(default_factory=list)
    diet_type: str = "balanced"

def lbs_to_kg(lbs): return round(lbs * 0.453592, 1)
def ft_in_to_cm(ft, inches=0): return round(ft * 30.48 + inches * 2.54, 1)

def parse_imperial(text):
    t, result = text.lower(), {}
    m = re.search(r'(\d+(?:\.\d+)?)\s*(lbs?|pounds?)', t)
    if m: result["weight_kg"] = lbs_to_kg(float(m.group(1)))
    m = re.search(r"(\d+)\s*(?:ft|feet|')\s*(\d+)\s*(?:in|inches|\")?", t)
    if m: result["height_cm"] = ft_in_to_cm(int(m.group(1)), int(m.group(2)))
    else:
        m = re.search(r"(\d+)\s*(?:ft|feet|')", t)
        if m: result["height_cm"] = ft_in_to_cm(int(m.group(1)))
    return result

def extract_profile_from_text(text):
    t, p = text.lower(), {}
    imp = parse_imperial(text)
    if "weight_kg" in imp: p["weight_kg"] = imp["weight_kg"]
    if "height_cm" in imp: p["height_cm"] = imp["height_cm"]
    def find(pat):
        m = re.search(pat, t)
        return float(m.group(1)) if m else None
    age = find(r'(\d+)\s*(year|years|yo|y\.o)')
    if age: p["age"] = int(age)
    if not p.get("weight_kg"):
        w = find(r'(\d+(?:\.\d+)?)\s*(kg|kgs)')
        if w: p["weight_kg"] = float(w)
    if not p.get("height_cm"):
        h = find(r'(\d+(?:\.\d+)?)\s*(cm)')
        if h: p["height_cm"] = float(h)
    if any(w in t for w in ["male","man"," guy"]): p["sex"] = "male"
    elif any(w in t for w in ["female","woman","girl"]): p["sex"] = "female"
    if any(w in t for w in ["lose","fat","cut","slim","shred"]): p["goal"] = "weight_loss"
    elif any(w in t for w in ["gain","muscle","bulk","mass"]): p["goal"] = "muscle_gain"
    elif any(w in t for w in ["maintain","stay"]): p["goal"] = "maintenance"
    if any(w in t for w in ["sedentary","no exercise","inactive","desk"]): p["activity_level"] = "sedentary"
    elif any(w in t for w in ["light","walk","once a week"]): p["activity_level"] = "light"
    elif any(w in t for w in ["moderate","3x","sometimes"]): p["activity_level"] = "moderate"
    elif any(w in t for w in ["active","daily","intense","5x","athlete"]): p["activity_level"] = "active"
    return p

def _ns(v): return re.sub(r"\s+", " ", str(v).strip().lower())
def _norm(v, m): return m.get(_ns(v))

def normalize_activity(raw):
    c = _ns(raw)
    return (c, True) if c in VALID_ACTIVITY_LEVELS else (_norm(c, ACTIVITY_NORM_MAP), False)

def normalize_goal(raw):
    c = _ns(raw)
    return (c, True) if c in VALID_GOALS else (_norm(c, GOAL_NORM_MAP), False)

def normalize_diet(raw):
    c = _ns(raw)
    return (c, True) if c in VALID_DIET_TYPES else (_norm(c, DIET_NORM_MAP), False)

def validate_and_build_profile(raw):
    data = {"medical_conditions": [], "diet_type": "balanced", **raw}
    for k in ["age","sex","height_cm","weight_kg","activity_level","goal"]:
        if not data.get(k): return None, f"Missing: {k}"
    try: age = int(data["age"])
    except: return None, "Age must be a number"
    sex = _ns(str(data["sex"]))
    if sex not in VALID_SEXES: return None, "Sex must be male or female"
    try: height_cm = float(data["height_cm"])
    except: return None, "Height must be numeric"
    try: weight_kg = float(data["weight_kg"])
    except: return None, "Weight must be numeric"
    activity, _ = normalize_activity(str(data["activity_level"]))
    if activity is None:
        activity = _llm_normalize("activity_level", str(data["activity_level"]))
    goal, _ = normalize_goal(str(data["goal"]))
    if goal is None:
        goal = _llm_normalize("goal", str(data["goal"]))
    diet, _ = normalize_diet(str(data.get("diet_type","balanced")))
    if diet is None: diet = "balanced"
    bmi = weight_kg / ((height_cm/100)**2)
    if age < 18: return None, "User is underage"
    if bmi < 18.5: return None, "BMI too low (underweight)"
    if bmi > 35: return None, "BMI too high (severely obese)"
    return UserProfile(age=age, sex=sex, height_cm=height_cm, weight_kg=weight_kg,
                       activity_level=activity, goal=goal,
                       medical_conditions=data.get("medical_conditions",[]),
                       diet_type=diet), None

def _llm_normalize(field, raw):
    allowed = {"activity_level":"sedentary, light, moderate, active",
               "goal":"weight_loss, maintenance, muscle_gain"}
    prompt = f'Map "{raw}" to one of: {allowed[field]}. Return ONLY: {{"value":"..."}}'
    r = client.chat.completions.create(model="llama-3.1-8b-instant",
        messages=[{"role":"user","content":prompt}], temperature=0)
    try: return json.loads(re.sub(r"```json|```","",r.choices[0].message.content))["value"]
    except: return list(VALID_ACTIVITY_LEVELS)[0] if field=="activity_level" else "maintenance"

CALC_TOOLS = [
    {"type":"function","function":{"name":"calculate_bmr","description":"Calculate BMR",
     "parameters":{"type":"object","required":["weight_kg","height_cm","age","sex"],
     "properties":{"weight_kg":{"type":"number"},"height_cm":{"type":"number"},
                   "age":{"type":"integer"},"sex":{"type":"string","enum":["male","female"]}}}}},
    {"type":"function","function":{"name":"calculate_tdee","description":"Calculate TDEE",
     "parameters":{"type":"object","required":["bmr","activity_level"],
     "properties":{"bmr":{"type":"number"},
                   "activity_level":{"type":"string","enum":["sedentary","light","moderate","active"]}}}}},
    {"type":"function","function":{"name":"apply_goal","description":"Adjust calories for goal",
     "parameters":{"type":"object","required":["tdee","goal"],
     "properties":{"tdee":{"type":"number"},
                   "goal":{"type":"string","enum":["weight_loss","muscle_gain","maintenance"]}}}}},
    {"type":"function","function":{"name":"calculate_macros","description":"Calculate macros",
     "parameters":{"type":"object","required":["calories","weight_kg","goal"],
     "properties":{"calories":{"type":"number"},"weight_kg":{"type":"number"},
                   "goal":{"type":"string","enum":["weight_loss","muscle_gain","maintenance"]}}}}}
]
_FN = {
    "calculate_bmr":    lambda weight_kg,height_cm,age,sex: round(10*weight_kg+6.25*height_cm-5*age+(5 if sex=="male" else -161),1),
    "calculate_tdee":   lambda bmr,activity_level: round(bmr*{"sedentary":1.2,"light":1.375,"moderate":1.55,"active":1.725}[activity_level],1),
    "apply_goal":       lambda tdee,goal: round(max(tdee+{"weight_loss":-400,"muscle_gain":300,"maintenance":0}[goal],1000),1),
    "calculate_macros": lambda calories,weight_kg,goal: {"protein_g":round(weight_kg*(2.0 if goal=="muscle_gain" else 1.8 if goal=="weight_loss" else 1.4)),"fat_g":round(calories*0.25/9),"carbs_g":round((calories-weight_kg*(2.0 if goal=="muscle_gain" else 1.8 if goal=="weight_loss" else 1.4)*4-calories*0.25)/4)}
}

def _direct_calculate(profile: UserProfile) -> dict:
    bmr    = round(10*profile.weight_kg + 6.25*profile.height_cm - 5*profile.age + (5 if profile.sex=="male" else -161))
    tdee   = round(bmr * {"sedentary":1.2,"light":1.375,"moderate":1.55,"active":1.725}[profile.activity_level])
    cal    = round(max(tdee + {"weight_loss":-400,"muscle_gain":300,"maintenance":0}[profile.goal], 1200))
    prot   = round(profile.weight_kg * (2.0 if profile.goal=="muscle_gain" else 1.8 if profile.goal=="weight_loss" else 1.4))
    fat    = round(cal * 0.25 / 9)
    carbs  = round((cal - prot*4 - cal*0.25) / 4)
    return {"bmr":bmr,"tdee":tdee,"daily_calories":cal,"macros":{"protein_g":prot,"fat_g":fat,"carbs_g":carbs}}

def run_calculator(profile: UserProfile) -> dict:
    # Always use the direct Mifflin-St Jeor formula — deterministic and correct.
    return _direct_calculate(profile)

def generate_explanation(profile: UserProfile, targets: dict) -> str:
    prompt = (f"Explain in 2 sentences (no medical advice):\n"
              f"{profile.age}yo {profile.sex}, {profile.weight_kg}kg, goal:{profile.goal}\n"
              f"Targets: {targets['daily_calories']} kcal, {targets['macros']}")
    r = client.chat.completions.create(model="llama-3.1-8b-instant",
        messages=[{"role":"user","content":prompt}], temperature=0.3)
    return r.choices[0].message.content.strip()

def build_food_db():
    foods = pd.read_csv(f"{DATA_DIR}/food.csv")
    fn    = pd.read_csv(f"{DATA_DIR}/food_nutrient.csv")
    fn["nutrient_id"] = fn["nutrient_id"].astype(int)
    filtered = fn[fn["nutrient_id"].isin(KEY_NUTRIENTS)].copy()
    filtered["nutrient_name"] = filtered["nutrient_id"].map(KEY_NUTRIENTS)
    pivoted = filtered.pivot_table(index="fdc_id",columns="nutrient_name",values="amount",aggfunc="first").reset_index()
    df = pivoted.merge(foods[["fdc_id","description"]], on="fdc_id")
    df = df.dropna(subset=["calories","protein","fat","carbs"])
    df = df[df["calories"]>0].reset_index(drop=True)
    df["food_name"] = df["description"].str.lower()
    return df[["food_name","calories","protein","carbs","fat"]]

def _usda(name):
    try:
        r = requests.get("https://api.nal.usda.gov/fdc/v1/foods/search",
            params={"query":name,"api_key":USDA_API_KEY,"pageSize":5,"dataType":"SR Legacy,Foundation"},timeout=6)
        foods = r.json().get("foods",[])
        if not foods: return None
        food = sorted(foods, key=lambda f:len(f.get("description","")))[0]
        nmap = {1003:"protein",1004:"fat",1005:"carbs",1008:"calories"}
        m = {nmap[n["nutrientId"]]:round(n.get("value",0),1) for n in food.get("foodNutrients",[]) if n.get("nutrientId") in nmap}
        return {**m,"food_name":food["description"].lower()}
    except: return None

def _off(name):
    try:
        r = requests.get("https://world.openfoodfacts.org/cgi/search.pl",
            params={"search_terms":name,"json":1,"page_size":5,"fields":"product_name,nutriments"},timeout=6)
        ps = [p for p in r.json().get("products",[]) if p.get("nutriments",{}).get("energy-kcal_100g")]
        if not ps: return None
        p = sorted(ps,key=lambda x:len(x.get("product_name","")))[0]
        n = p["nutriments"]
        return {"calories":round(n.get("energy-kcal_100g",0),1),"protein":round(n.get("proteins_100g",0),1),
                "fat":round(n.get("fat_100g",0),1),"carbs":round(n.get("carbohydrates_100g",0),1),
                "food_name":p.get("product_name",name).lower()}
    except: return None

JUNK = ["baby","candies","candy","instant","dry mix","formula","infant"]

class FoodDB:
    def __init__(self, df):
        self.df = df.dropna(subset=["calories","protein","carbs","fat"]).copy()

    def _best(self, matches):
        clean = matches[~matches["food_name"].str.contains("|".join(JUNK),na=False)]
        pool  = clean if not clean.empty else matches
        return pool.loc[pool["food_name"].str.len().idxmin()].to_dict()

    def get(self, name):
        name = name.lower().strip()
        m = self.df[self.df["food_name"].str.contains(name,na=False,regex=False)]
        if not m.empty: return self._best(m)
        for w in name.split():
            if len(w)<3: continue
            m = self.df[self.df["food_name"].str.contains(w,na=False,regex=False)]
            if not m.empty: return self._best(m)
        u = _usda(name)
        if u: return u
        o = _off(name)
        if o: return o
        return None

    def macros(self, name, grams):
        food = self.get(name)
        if not food: return None
        f = grams/100
        return {"food_name":food["food_name"],"grams":grams,
                "calories":round(food["calories"]*f,1),"protein":round(food["protein"]*f,1),
                "carbs":round(food["carbs"]*f,1),"fat":round(food["fat"]*f,1)}

    def meal(self, items):
        total, details = {"calories":0,"protein":0,"carbs":0,"fat":0}, []
        for name, grams in items:
            m = self.macros(name, grams)
            if not m: continue
            details.append(m)
            for k in total: total[k] += m[k]
        return {"items":details,"macros":{k:round(v,1) for k,v in total.items()}}

print("Loading food database...")
try:
    food_df   = build_food_db()
    db        = FoodDB(food_df)
    _idx, _records = get_or_build_index(food_df)
    retriever = FoodRetriever(_idx, _records)
    print(f"Food database and RAG index ready - {len(food_df)} foods")
except Exception as e:
    print(f"Warning: Could not load local food DB ({e}), will use APIs only")
    db        = None
    retriever = None

def _macros_from_record(record: dict, grams: float) -> dict:
    f = grams / 100
    return {
        "food_name": record["food_name"],
        "grams":     round(grams),
        "calories":  round(record["calories"] * f, 1),
        "protein":   round(record["protein"]  * f, 1),
        "carbs":     round(record["carbs"]    * f, 1),
        "fat":       round(record["fat"]      * f, 1),
    }

def _match_record(food_name: str, candidates: list[dict]) -> dict | None:
    name = food_name.lower().strip()
    # 1. Exact substring
    for rec in candidates:
        if name in rec["food_name"] or rec["food_name"] in name:
            return rec
    # 2. Word-overlap: find candidate with most matching significant words
    name_words = {w for w in name.split() if len(w) >= 4}
    if name_words:
        best_score, best_rec = 0, None
        for rec in candidates:
            cwords = set(rec["food_name"].split())
            score  = len(name_words & cwords)
            if score > best_score:
                best_score, best_rec = score, rec
        if best_score > 0:
            return best_rec
    return None

# Meal-specific retrieval queries — forces different foods per meal slot
_MEAL_QUERIES = {
    "breakfast": [
        "whole egg scrambled egg yogurt cheese milk dairy breakfast",
        "oatmeal oats banana toast bread cereal whole grain breakfast",
        "egg yolk salmon avocado whole milk fat breakfast",
    ],
    "lunch": [
        "chicken breast turkey breast poultry cooked lunch",
        "white rice cooked potato sweet potato bread lunch grain",
        "salmon cooked whole egg cheese avocado lunch fat",
    ],
    "dinner": [
        "salmon beef ground turkey cooked fish dinner",
        "sweet potato baked potato pasta brown rice dinner grain",
        "beef whole egg cheese olive salmon dinner fat",
    ],
    "snack": [
        "greek yogurt cottage cheese string cheese dairy snack protein",
        "banana apple orange fruit crackers rice cake snack",
        "whole milk yogurt cheese nut butter snack fat",
    ],
}

def generate_meal_plan(targets: dict, profile: UserProfile, model_variant: str = "M1 - Consistent") -> dict:
    cal   = targets["daily_calories"]
    prot  = targets["macros"]["protein_g"]
    fat   = targets["macros"]["fat_g"]
    carbs = targets["macros"]["carbs_g"]

    def p_ratio(r): return (r["protein"] * 4 / r["calories"]) if r["calories"] > 0 else 0
    def c_ratio(r): return (r["carbs"]   * 4 / r["calories"]) if r["calories"] > 0 else 0
    def f_ratio(r): return (r["fat"]     * 9 / r["calories"]) if r["calories"] > 0 else 0

    def _pick_foods(cands, meal_prot, meal_fat, meal_carbs, meal_cal):
        usable = [r for r in cands if r["calories"] > 0]
        if not usable:
            return []

        # Protein food: prefer sources with fat >= 3g/100g (eggs, salmon, beef)
        # to avoid zero-fat picks like canned tuna
        protein_pool = [r for r in usable if p_ratio(r) > 0.20 and r["fat"] >= 3]
        if not protein_pool:
            protein_pool = [r for r in usable if p_ratio(r) > 0.20]
        if not protein_pool:
            protein_pool = usable

        by_protein = sorted(protein_pool, key=p_ratio, reverse=True)
        by_carbs   = sorted(usable,       key=c_ratio, reverse=True)
        by_fat     = sorted(usable,       key=f_ratio, reverse=True)

        items, chosen = [], set()

        # 1. Protein source (with some fat)
        pf = by_protein[0]
        chosen.add(pf["food_name"])
        g = max(50, min(300, round(meal_prot / (pf["protein"] / 100)))) if pf["protein"] > 0 else 150
        items.append(_macros_from_record(pf, g))

        # 2. Carb source — scaled to hit carb target
        for cf in by_carbs:
            if cf["food_name"] in chosen:
                continue
            chosen.add(cf["food_name"])
            g = max(50, min(300, round(meal_carbs / (cf["carbs"] / 100)))) if cf["carbs"] > 0 else 150
            items.append(_macros_from_record(cf, g))
            break

        # 3. Fat/filler — pick highest-fat food to cover the fat target
        used_fat = sum(i["fat"] for i in items)
        remaining_fat = meal_fat - used_fat
        for ff in by_fat:
            if ff["food_name"] in chosen:
                continue
            used_cal = sum(i["calories"] for i in items)
            remaining_cal = meal_cal - used_cal
            if remaining_cal < 30:
                break
            chosen.add(ff["food_name"])
            # Scale to remaining calories, but at least enough to contribute fat
            g = max(30, min(250, round(remaining_cal / (ff["calories"] / 100))))
            items.append(_macros_from_record(ff, g))
            break

        return items

    meals = {}

    for meal_name, pct in MEAL_SPLITS.items():
        meal_cal   = round(cal   * pct)
        meal_prot  = round(prot  * pct)
        meal_fat   = round(fat   * pct)
        meal_carbs = round(carbs * pct)

        # Meal-specific queries ensure different foods per slot
        candidates: list[dict] = []
        if retriever:
            seen: set[str] = set()
            dt = profile.diet_type
            for query in _MEAL_QUERIES.get(meal_name, _MEAL_QUERIES["lunch"]):
                for rec in retriever.retrieve(query, k=8, diet_type=dt):
                    if rec["food_name"] not in seen:
                        seen.add(rec["food_name"])
                        candidates.append(rec)

        items_with_macros = _pick_foods(candidates, meal_prot, meal_fat, meal_carbs, meal_cal)

        # Scale all portions so this meal hits its calorie target
        if items_with_macros:
            achieved = sum(i["calories"] for i in items_with_macros)
            if achieved > 0:
                scale = meal_cal / achieved
                scaled = []
                for i in items_with_macros:
                    new_grams = max(30, min(400, round(i["grams"] * scale)))
                    ratio = new_grams / i["grams"] if i["grams"] > 0 else 1
                    scaled.append({
                        "food_name": i["food_name"], "grams": new_grams,
                        "calories":  round(i["calories"] * ratio, 1),
                        "protein":   round(i["protein"]  * ratio, 1),
                        "carbs":     round(i["carbs"]    * ratio, 1),
                        "fat":       round(i["fat"]      * ratio, 1),
                    })
                items_with_macros = scaled

        total = {k: round(sum(i[k] for i in items_with_macros), 1) for k in ["calories","protein","carbs","fat"]}
        meals[meal_name] = {"items": items_with_macros, "macros": total}

    # ── Final global re-scale: close the gap between planned total and goal ─
    planned_cal = sum(m["macros"]["calories"] for m in meals.values())
    if planned_cal > 0 and abs(planned_cal - cal) > 5:
        global_scale = cal / planned_cal
        for meal_name, meal_data in meals.items():
            rescaled = []
            for item in meal_data["items"]:
                if item["grams"] <= 0:
                    rescaled.append(item)
                    continue
                new_grams = max(30, min(400, round(item["grams"] * global_scale)))
                ratio = new_grams / item["grams"]
                rescaled.append({
                    "food_name": item["food_name"],
                    "grams":     new_grams,
                    "calories":  round(item["calories"] * ratio, 1),
                    "protein":   round(item["protein"]  * ratio, 1),
                    "carbs":     round(item["carbs"]    * ratio, 1),
                    "fat":       round(item["fat"]      * ratio, 1),
                })
            meal_totals = {k: round(sum(i[k] for i in rescaled), 1)
                           for k in ["calories","protein","carbs","fat"]}
            meals[meal_name] = {"items": rescaled, "macros": meal_totals}

    # ── Macro rebalancing: calorie-neutral protein → carb swap ──────────────
    # Since protein and carbs are both 4 kcal/g, we can reduce the protein food
    # and add those same calories back as carbs with zero net calorie change.
    planned_prot  = sum(m["macros"]["protein"] for m in meals.values())
    prot_excess   = planned_prot - prot  # positive = too much protein
    if abs(prot_excess) > 5:
        for meal_name, pct in MEAL_SPLITS.items():
            meal_data = meals.get(meal_name, {})
            items = [dict(i) for i in meal_data.get("items", [])]
            if len(items) < 2:
                continue

            def p_conc(i): return i["protein"] / i["calories"] if i["calories"] > 0 else 0
            def c_conc(i): return i["carbs"]   / i["calories"] if i["calories"] > 0 else 0

            p_idx = max(range(len(items)), key=lambda x: p_conc(items[x]))
            c_idx = max(range(len(items)), key=lambda x: c_conc(items[x]))
            if p_idx == c_idx:
                continue

            pf = items[p_idx]
            cf = items[c_idx]
            if pf["grams"] <= 0 or pf["protein"] <= 0 or cf["grams"] <= 0 or cf["calories"] <= 0:
                continue

            # Grams to remove from protein food for this meal's share of the excess
            meal_excess    = prot_excess * pct
            grams_remove   = round(meal_excess / (pf["protein"] / pf["grams"]))
            grams_remove   = max(0, min(grams_remove, pf["grams"] - 30))
            if grams_remove <= 0:
                continue

            freed_cal   = grams_remove * (pf["calories"] / pf["grams"])
            grams_add   = min(350 - cf["grams"], round(freed_cal / (cf["calories"] / cf["grams"])))

            # Apply reduction to protein food
            new_pg = pf["grams"] - grams_remove
            rp = new_pg / pf["grams"]
            items[p_idx] = {"food_name": pf["food_name"], "grams": new_pg,
                            "calories": round(pf["calories"]*rp,1), "protein": round(pf["protein"]*rp,1),
                            "carbs":    round(pf["carbs"]   *rp,1), "fat":     round(pf["fat"]    *rp,1)}

            # Apply addition to carb food
            if grams_add > 0:
                new_cg = cf["grams"] + grams_add
                rc = new_cg / cf["grams"]
                items[c_idx] = {"food_name": cf["food_name"], "grams": new_cg,
                                "calories": round(cf["calories"]*rc,1), "protein": round(cf["protein"]*rc,1),
                                "carbs":    round(cf["carbs"]   *rc,1), "fat":     round(cf["fat"]    *rc,1)}

            meal_totals = {k: round(sum(i[k] for i in items), 1) for k in ["calories","protein","carbs","fat"]}
            meals[meal_name] = {"items": items, "macros": meal_totals}

    total = {k: round(sum(m["macros"][k] for m in meals.values()), 1) for k in ["calories","protein","carbs","fat"]}
    return {"meals": meals, "total_macros": total}

def parse_dislikes(feedback: str) -> list:
    prompt = f'Extract disliked foods from: "{feedback}"\nReturn ONLY JSON array: ["food1","food2"]'
    r = client.chat.completions.create(model="llama-3.1-8b-instant",
        messages=[{"role":"user","content":prompt}], temperature=0)
    try: return json.loads(re.sub(r"```json|```","",r.choices[0].message.content).strip())
    except: return []

def _dislike_match(food_name: str, dislikes: list) -> bool:
    """Return True if food_name matches any disliked item, handling plural/singular."""
    fn = food_name.lower()
    for d in dislikes:
        d = d.lower().strip()
        if not d:
            continue
        # Direct substring check
        if d in fn:
            return True
        # Plural -> singular: strip trailing 's' or 'es'
        stem = d.rstrip("s").rstrip("e") if d.endswith("es") else d.rstrip("s")
        if len(stem) >= 3 and stem in fn:
            return True
        # Singular -> plural: check if word root of food name matches
        for word in fn.split(",")[0].split():  # check first part of food name
            word = word.strip()
            if word == d or word == stem or word.rstrip("s") == stem:
                return True
    return False

def apply_substitutions(meal_plan: dict, feedback: str) -> tuple:
    dislikes = parse_dislikes(feedback)
    if not dislikes:
        return meal_plan, []

    changes = []
    for mn, md in meal_plan["meals"].items():
        new_items = []
        for item in md["items"]:
            fn    = item["food_name"].lower()
            hated = _dislike_match(fn, dislikes)

            if hated and retriever:
                # Query by nutritional profile — NOT by food name.
                # Querying "similar to salmon" returns only salmon variants which all get
                # filtered. Querying by macros returns diverse foods with the same nutritional
                # profile (chicken, turkey, beef, tofu, etc.).
                per100_cal  = (item["calories"] / item["grams"] * 100) if item["grams"] > 0 else item["calories"]
                per100_prot = (item["protein"]  / item["grams"] * 100) if item["grams"] > 0 else item["protein"]
                per100_fat  = (item["fat"]      / item["grams"] * 100) if item["grams"] > 0 else item["fat"]
                query = (
                    f"{per100_cal:.0f} calorie {per100_prot:.0f}g protein "
                    f"{per100_fat:.0f}g fat food whole unprocessed"
                )
                candidates = retriever.retrieve(query, k=60)
                found = False
                for rec in candidates:
                    cname = rec["food_name"]
                    if cname == fn:
                        continue
                    # Simple word-level check for candidates — just exclude obvious matches
                    if any(d.lower().rstrip("s") in cname.lower() for d in dislikes if len(d) >= 3):
                        continue
                    # Scale grams to match original calorie contribution
                    if rec["calories"] > 0 and item["calories"] > 0:
                        new_grams = max(30, min(400, round((item["calories"] / rec["calories"]) * 100)))
                    else:
                        new_grams = item["grams"]
                    replacement = _macros_from_record(rec, new_grams)
                    changes.append(f"**{item['food_name']}** -> **{cname}**")
                    new_items.append(replacement)
                    found = True
                    break
                if not found:
                    new_items.append(item)
            else:
                new_items.append(item)

        total = {k: round(sum(i[k] for i in new_items), 1) for k in ["calories","protein","carbs","fat"]}
        meal_plan["meals"][mn] = {"items": new_items, "macros": total}

    meal_plan["total_macros"] = {
        k: round(sum(m["macros"][k] for m in meal_plan["meals"].values()), 1)
        for k in ["calories","protein","carbs","fat"]
    }
    return meal_plan, changes

def extract_inbody(image_path: str) -> dict:
    defaults = {"weight_kg":None,"skeletal_muscle_mass_kg":None,"body_fat_mass_kg":None,
                "body_fat_percent":None,"bmi":None,"bmr_kcal":None,
                "visceral_fat_level":None,"total_body_water_L":None,"height_cm":None}
    try:
        with open(image_path,"rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        ext  = image_path.split(".")[-1].lower()
        mime = "image/png" if ext=="png" else "image/jpeg"
        prompt = ("Extract all body composition data from this InBody scan.\n"
                  "Return ONLY a raw JSON object - no markdown, no explanation, no code fences.\n"
                  "Use exactly these keys (null if not visible):\n"
                  '{"weight_kg":null,"skeletal_muscle_mass_kg":null,"body_fat_mass_kg":null,'
                  '"body_fat_percent":null,"bmi":null,"bmr_kcal":null,"visceral_fat_level":null,'
                  '"total_body_water_L":null,"height_cm":null}')
        r = client.chat.completions.create(model=VISION_MODEL,
            messages=[{"role":"user","content":[
                {"type":"image_url","image_url":{"url":f"data:{mime};base64,{b64}"}},
                {"type":"text","text":prompt}
            ]}], temperature=0)
        raw = re.sub(r"```json|```","", r.choices[0].message.content or "").strip()
        m = re.search(r'\{.*?\}', raw, re.DOTALL)
        if m:
            raw = m.group(0)
        if raw:
            parsed = json.loads(raw)
            return {**defaults, **{k:v for k,v in parsed.items() if k in defaults}}
    except Exception:
        pass
    return defaults

def format_plan(plan: dict, targets: dict, explanation: str) -> str:
    t   = plan["total_macros"]
    tgt = targets["macros"]
    cal_err = round(abs(t["calories"]-targets["daily_calories"])/targets["daily_calories"]*100,1)

    lines = [
        "## Daily Targets",
        f"| Calories | Protein | Fat | Carbs |",
        f"|----------|---------|-----|-------|",
        f"| **{targets['daily_calories']} kcal** | **{tgt['protein_g']}g** | **{tgt['fat_g']}g** | **{tgt['carbs_g']}g** |",
        "",
        explanation,
        "",
        "---",
        "## Meal Plan",
        ""
    ]

    for meal_name, meal_data in plan["meals"].items():
        m = meal_data["macros"]
        lines.append(f"### {meal_name.capitalize()}")
        lines.append(f"*{m['calories']} kcal | P:{m['protein']}g  F:{m['fat']}g  C:{m['carbs']}g*")
        lines.append("")
        for item in meal_data["items"]:
            lines.append(f"- **{item['food_name'].title()}** - {item['grams']}g "
                         f"- {item['calories']} kcal - P:{item['protein']}g")
        lines.append("")

    lines += [
        "---",
        "## Day Total",
        f"| | Calories | Protein | Fat | Carbs |",
        f"|--|----------|---------|-----|-------|",
        f"| **Achieved** | {t['calories']} | {t['protein']}g | {t['fat']}g | {t['carbs']}g |",
        f"| **Target**   | {targets['daily_calories']} | {tgt['protein_g']}g | {tgt['fat_g']}g | {tgt['carbs_g']}g |",
        f"| **Error**    | {cal_err}% | - | - | - |",
    ]
    return "\n".join(lines)

def run_pipeline(raw_input: dict, model_variant: str = "M1 - Consistent"):
    profile, err = validate_and_build_profile(raw_input)
    if err: return None, None, None, f"X {err}"
    targets = run_calculator(profile)
    plan    = generate_meal_plan(targets, profile, model_variant)
    return profile, targets, plan, None

