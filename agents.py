"""The agents, and the LangGraph flow that connects the chef and the checker."""
import hashlib
import io
import json
import re
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator

import llm

STAPLES = ["salt", "pepper", "water", "oil"]
MAX_ATTEMPTS = 3  # first try plus two retries
WANTED = 3
GOALS = {
    "build muscle": "high in protein",
    "lose fat": "filling, balanced and lighter in calories",
    "stay healthy": "balanced, with plenty of vegetables",
    "eat clean": "mostly whole, minimally processed foods",
    "save time": "ready in 15 minutes or less",
}
MAX_TO_BUY = 2
CACHE = Path(__file__).with_name(".cache")


class Ingredients(BaseModel):
    items: list[str]


class Recipe(BaseModel):
    name: str
    uses: list[str] = Field(description="Items taken from the fridge list, spelled exactly as listed")
    staples: list[str] = Field(description="Basic staples used")
    to_buy: list[str] = Field(description="Extra items the user must buy")
    steps: list[str]
    dish: str = Field(description="Closest well-known dish name, for finding a photo, e.g. 'vegetable fried rice'")
    similar_dishes: list[str] = Field(description="Two well-known finished dishes that look most like this one, "
                                                  "as Wikipedia article titles, e.g. 'Chana masala', 'Fried rice'")
    looks_like: str = Field(description="One or two sentences on how the finished plate should look")


    meal_type: str = Field(description="One of: Breakfast, Lunch, Dinner, Snacks")
    minutes: int = Field(description="Total time to make it")
    kcal: int = Field(description="Estimated calories per serving")
    protein_g: int = Field(description="Estimated grams of protein per serving")
    carbs_g: int = Field(description="Estimated grams of carbohydrate per serving")
    fat_g: int = Field(description="Estimated grams of fat per serving")
    vitamins: list[str] = Field(description="Up to five main vitamins (not minerals) per serving with estimated "
                                            "amounts in mg or µg, e.g. 'Vitamin C 25 mg', 'Vitamin B12 1 µg'")

    @field_validator("vitamins")
    @classmethod
    def vitamins_only(cls, items):
        return [item for item in items if item.lower().startswith(("vitamin", "folate"))]


class Recipes(BaseModel):
    recipes: list[Recipe]


class Verdict(BaseModel):
    recipe_name: str
    safe: bool
    reason: str


class Review(BaseModel):
    verdicts: list[Verdict]


def clean(text):
    return " ".join(text.lower().split())


# Vision agent ---------------------------------------------------------------

def prepare_photo(raw):
    """Turn the photo upright, shrink it and drop its metadata (e.g. location)."""
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    image.thumbnail((1536, 1536))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()


def find_ingredients(raw):
    photo = prepare_photo(raw)
    cached = CACHE / (hashlib.sha256(photo).hexdigest() + ".json")
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))

    found = llm.ask_json(
        "List the food ingredients you can clearly see in this fridge photo. "
        "Use short common names. Do not guess what is inside closed or opaque containers.",
        Ingredients, image=photo)
    items = list(dict.fromkeys(clean(i) for i in found.items if i.strip()))
    CACHE.mkdir(exist_ok=True)
    cached.write_text(json.dumps(items), encoding="utf-8")
    return items


# Chef agent -----------------------------------------------------------------

class State(TypedDict):
    ingredients: list[str]
    diet: str
    goal: str
    allergies: list[str]
    approved: list[Recipe]
    draft: list[Recipe]
    problems: list[str]
    attempts: int


def chef(state):
    needed = WANTED - len(state["approved"])
    prompt = (
        f"Suggest {needed} different simple recipes.\n"
        f"Fridge list: {', '.join(state['ingredients'])}\n"
        f"Staples you may also use: {', '.join(STAPLES)}\n"
        f"Each recipe may need at most {MAX_TO_BUY} extra items; put them in to_buy.\n"
        f"Diet: {state['diet']}\n"
        f"Goal: {GOALS.get(state['goal'], 'no particular goal')}\n"
        f"Allergies (never include these): {', '.join(state['allergies']) or 'none'}\n"
    )
    if state["approved"]:
        prompt += "Already chosen, do not repeat: " + ", ".join(r.name for r in state["approved"]) + "\n"
    if state["problems"]:
        prompt += "Your last attempt was rejected because:\n- " + "\n- ".join(state["problems"])
    draft = llm.ask_json(prompt, Recipes).recipes
    return {"draft": draft, "attempts": state["attempts"] + 1}


# Checker agent --------------------------------------------------------------

def rule_problem(recipe, ingredients, allergies):
    """Checks plain code can do reliably. Returns a reason, or None."""
    have = {clean(i) for i in ingredients}
    missing = [i for i in recipe.uses if clean(i) not in have]
    if missing:
        return f"uses items that are not in the fridge: {', '.join(missing)}"
    not_staples = [s for s in recipe.staples if not any(w in clean(s).split() for w in STAPLES)]
    if not_staples:
        return f"calls these staples, but they are not: {', '.join(not_staples)}"
    if len(recipe.to_buy) > MAX_TO_BUY:
        return "needs too many extra items"
    text = clean(" ".join([recipe.name, *recipe.uses, *recipe.staples, *recipe.to_buy, *recipe.steps,
                           recipe.dish, recipe.looks_like]))
    for allergy in allergies:
        word = clean(allergy).rstrip("s")
        if word and re.search(rf"\b{re.escape(word)}(s|es)?\b", text):
            return f"contains {allergy}"
    return None


def checker(state):
    passed, problems = [], []
    for recipe in state["draft"]:
        reason = rule_problem(recipe, state["ingredients"], state["allergies"])
        if reason:
            problems.append(f"{recipe.name}: {reason}")
        else:
            passed.append(recipe)

    # Diet and hidden allergens (e.g. nuts in pesto) need judgement.
    if passed and (state["diet"] != "no restriction" or state["allergies"]):
        review = llm.ask_json(
            "You are a strict food checker. For each recipe, say whether it is safe for this person, "
            "including hidden ingredients. If in doubt, it is not safe.\n"
            f"Diet: {state['diet']}\nAllergies: {', '.join(state['allergies']) or 'none'}\n"
            f"Recipes: {json.dumps([r.model_dump(exclude={"similar_dishes", "vitamins"}) for r in passed])}",
            Review)
        verdicts = {clean(v.recipe_name): v for v in review.verdicts}
        safe = []
        for recipe in passed:
            verdict = verdicts.get(clean(recipe.name))
            if verdict and verdict.safe:
                safe.append(recipe)
            else:
                problems.append(f"{recipe.name}: {verdict.reason if verdict else 'could not be checked'}")
        passed = safe

    approved = list(state["approved"])
    names = {clean(r.name) for r in approved}
    for recipe in passed:
        if clean(recipe.name) not in names and len(approved) < WANTED:
            approved.append(recipe)
            names.add(clean(recipe.name))
    return {"approved": approved, "problems": problems}


def after_check(state):
    done = len(state["approved"]) >= WANTED or state["attempts"] >= MAX_ATTEMPTS
    return END if done else "chef"


def build_graph():
    graph = StateGraph(State)
    graph.add_node("chef", chef)
    graph.add_node("checker", checker)
    graph.add_edge(START, "chef")
    graph.add_edge("chef", "checker")
    graph.add_conditional_edges("checker", after_check, ["chef", END])
    return graph.compile()


def suggest_recipes(ingredients, diet="no restriction", allergies=(), goal=""):
    result = build_graph().invoke({
        "ingredients": [clean(i) for i in ingredients], "diet": diet, "goal": goal, "allergies": list(allergies),
        "approved": [], "draft": [], "problems": [], "attempts": 0})
    return result["approved"]


# Shopping agent (plain code: no AI needed) -----------------------------------

def shopping_list(recipe, ingredients):
    have = {clean(i) for i in ingredients}
    return [item for item in recipe.to_buy if clean(item) not in have]
