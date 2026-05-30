import os
import tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app import (
    extract_profile_from_text,
    validate_and_build_profile,
    run_calculator,
    generate_meal_plan,
    generate_explanation,
    apply_substitutions,
    extract_inbody,
)

api = FastAPI(title="Nutrition Planner API", version="2.0.0")

api.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _build_response(profile, targets, plan, explanation, extra=None):
    result = {
        "profile":     profile.__dict__,
        "targets":     targets,
        "plan":        plan,
        "explanation": explanation,
    }
    if extra:
        result.update(extra)
    return result


# ── Request models ──────────────────────────────────────────────────────────

class TextRequest(BaseModel):
    text:  str
    model: str = "M1 - Consistent"

class FormRequest(BaseModel):
    age:            int
    sex:            str
    weight_kg:      float
    height_cm:      float
    activity_level: str
    goal:           str
    diet_type:      str = "balanced"
    model:          str = "M1 - Consistent"

class SwapRequest(BaseModel):
    plan:     dict
    targets:  dict
    profile:  dict
    feedback: str


# ── Endpoints ────────────────────────────────────────────────────────────────

@api.post("/api/plan/text")
def plan_from_text(req: TextRequest):
    raw = extract_profile_from_text(req.text)
    missing = [k for k in ["age", "sex", "weight_kg", "height_cm", "activity_level", "goal"]
               if not raw.get(k)]
    if missing:
        raise HTTPException(400, f"Could not extract from text: {', '.join(missing)}")

    profile, err = validate_and_build_profile(raw)
    if err:
        raise HTTPException(400, err)

    targets     = run_calculator(profile)
    plan        = generate_meal_plan(targets, profile, req.model)
    explanation = generate_explanation(profile, targets)
    return _build_response(profile, targets, plan, explanation)


@api.post("/api/plan/form")
def plan_from_form(req: FormRequest):
    raw   = req.model_dump()
    model = raw.pop("model")

    profile, err = validate_and_build_profile(raw)
    if err:
        raise HTTPException(400, err)

    targets     = run_calculator(profile)
    plan        = generate_meal_plan(targets, profile, model)
    explanation = generate_explanation(profile, targets)
    return _build_response(profile, targets, plan, explanation)


@api.post("/api/plan/inbody")
async def plan_from_inbody(
    file:           UploadFile = File(...),
    age:            int        = Form(...),
    sex:            str        = Form(...),
    activity_level: str        = Form(...),
    goal:           str        = Form(...),
    model:          str        = Form("M1 - Consistent"),
):
    ext = os.path.splitext(file.filename or "scan.jpg")[1] or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        inbody = extract_inbody(tmp_path)
    finally:
        os.unlink(tmp_path)

    raw = {
        "age":            age,
        "sex":            sex,
        "weight_kg":      inbody.get("weight_kg") or 70,
        "height_cm":      inbody.get("height_cm") or 170,
        "activity_level": activity_level,
        "goal":           goal,
    }
    profile, err = validate_and_build_profile(raw)
    if err:
        raise HTTPException(400, err)

    targets     = run_calculator(profile)
    plan        = generate_meal_plan(targets, profile, model)
    explanation = generate_explanation(profile, targets)
    return _build_response(profile, targets, plan, explanation, {"inbody_data": inbody})


@api.post("/api/swap")
def swap_foods(req: SwapRequest):
    updated_plan, changes = apply_substitutions(req.plan, req.feedback)
    return {"plan": updated_plan, "changes": changes}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:api", host="0.0.0.0", port=8000, reload=True)
