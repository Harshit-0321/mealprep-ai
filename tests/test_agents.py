"""Offline tests: a fake model stands in for Gemini, so no key is needed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import agents
import evaluate
import llm
import visuals


def recipe(name, **changes):
    data = dict(name=name, uses=["egg"], staples=["salt"], to_buy=[], steps=["Cook it."],
                dish="omelette", looks_like="Golden.",
                meal_type="Breakfast", minutes=10, kcal=300, protein_g=20,
                similar_dishes=["Omelette"], carbs_g=5, fat_g=15, vitamins=["Vitamin A 200 µg"])
    return agents.Recipe(**{**data, **changes})


def test_rules():
    check = lambda r, allergies=(): agents.rule_problem(r, ["egg", "eggplant"], allergies)
    assert check(recipe("Omelette")) is None
    assert "not in the fridge" in check(recipe("A", uses=["ham"]))
    assert "staples" in check(recipe("B", staples=["butter"]))
    assert "too many" in check(recipe("C", to_buy=["a", "b", "c"]))
    assert "contains" in check(recipe("D"), ["eggs"])
    assert check(recipe("E", uses=["eggplant"]), ["egg"]) is None


def test_retries_stop(monkeypatch):
    calls = []

    def fake(prompt, schema, image=None):
        calls.append(prompt)
        return agents.Recipes(recipes=[recipe("Bad", uses=["ham"])])

    monkeypatch.setattr(llm, "ask_json", fake)
    assert agents.suggest_recipes(["egg"]) == []
    assert len(calls) == agents.MAX_ATTEMPTS
    assert "rejected" in calls[1]


def test_unsafe_recipe_is_replaced(monkeypatch):
    drafts = iter([["One", "Two", "Pesto"], ["Three"]])

    def fake(prompt, schema, image=None):
        if schema is agents.Recipes:
            return agents.Recipes(recipes=[recipe(n) for n in next(drafts)])
        names = [n for n in ("One", "Two", "Pesto", "Three") if f'"name": "{n}"' in prompt]
        return agents.Review(verdicts=[agents.Verdict(recipe_name=n, safe=n != "Pesto", reason="nuts")
                                       for n in names])

    monkeypatch.setattr(llm, "ask_json", fake)
    result = agents.suggest_recipes(["egg"], allergies=["nut"])
    assert [r.name for r in result] == ["One", "Two", "Three"]


def test_shopping_and_scoring():
    assert agents.shopping_list(recipe("X", to_buy=["Egg", "rice"]), ["egg"]) == ["rice"]
    assert evaluate.score(["eggs", "milk", "tomatoes"], ["egg", "semi skimmed milk", "ham"]) == 2


def test_photo_choice():
    reply = {"query": {"pages": {
        "2": {"index": 2, "title": "Fried rice", "description": "Chinese rice dish", "pageimage": "Rice.jpg", "thumbnail": {"source": "u2"}},
        "1": {"index": 1, "title": "Wok", "description": "Cooking pan", "pageimage": "Wok.jpg", "thumbnail": {"source": "u1"}}}}}
    image, title, source = visuals.pick_photo(reply, "vegetable fried rice")
    assert (image, title) == ("u2", "Fried rice") and source.endswith("File:Rice.jpg")
    assert visuals.pick_photo({}, "soup") is None


def test_no_meat_photo_for_meatless_dish():
    page = {"title": "Fried rice", "description": "Chinese rice dish", "pageimage": "Fried_rice_with_seafood.jpg", "thumbnail": {"source": "u"}}
    reply = {"query": {"pages": {"1": page}}}
    assert visuals.pick_photo(reply, "vegetable fried rice") is None
    assert visuals.pick_photo(reply, "seafood fried rice")


def test_no_photo_of_a_person():
    page = {"title": "Jerry Rice", "description": "American football player (born 1962)",
            "pageimage": "Jerry_Rice.jpg", "thumbnail": {"source": "u"}}
    assert visuals.pick_photo({"query": {"pages": {"1": page}}}, "tomato onion rice bowl") is None


def test_web_api(monkeypatch):
    from fastapi.testclient import TestClient

    import server

    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: agents.Recipes(recipes=[recipe("Omelette", to_buy=["chives"])]))
    client = TestClient(server.app, base_url="http://localhost")
    assert client.get("/").status_code == 200
    reply = client.post("/api/recipes", json={"ingredients": ["egg"], "goal": "save time"}).json()
    assert reply["recipes"][0]["shopping"] == ["chives"]
    assert client.post("/api/recipes", json={"ingredients": []}).status_code == 400
    assert client.get("/", headers={"host": "evil.example"}).status_code == 400


def test_photo_falls_back_to_simpler_names(monkeypatch):
    asked = []

    def search(query):
        asked.append(query)
        if query != "Chana masala":
            return {}
        page = {"title": "Chana masala", "description": "Chickpea curry dish",
                "pageimage": "Chana.jpg", "thumbnail": {"source": "u"}}
        return {"query": {"pages": {"1": page}}}

    monkeypatch.setattr(visuals, "search_wikipedia", search)
    found = visuals.find_dish_photo("mashed sweet potato with chickpeas", ["Chana masala"])
    assert found[1] == "Chana masala"
    assert asked == ["mashed sweet potato with chickpeas", "Chana masala"]
    assert visuals.photo_queries("mashed sweet potato with chickpeas")[1:] == ["mashed sweet potato"]


def test_photo_must_be_the_same_kind_of_dish():
    def reply(title):
        page = {"title": title, "description": "Fried snack dish", "pageimage": "A.jpg", "thumbnail": {"source": "u"}}
        return {"query": {"pages": {"1": page}}}

    assert visuals.pick_photo(reply("Curry puff"), "Sweet potato curry") is None
    assert visuals.pick_photo(reply("Sweet potato pie"), "sweet potato") is None
    assert visuals.pick_photo(reply("Baked potato"), "Sweet potato curry") is None
    assert visuals.pick_photo(reply("Japanese curry"), "Sweet potato curry")
    assert visuals.pick_photo(reply("Tomato and scrambled eggs"), "scrambled eggs with tomatoes")


def test_only_vitamins_are_listed_as_vitamins():
    r = recipe("A", vitamins=["Vitamin C 20 mg", "Iron 5 mg", "Potassium 700 mg", "Folate 90 µg"])
    assert r.vitamins == ["Vitamin C 20 mg", "Folate 90 µg"]


def test_photo_library_is_used_when_no_article_fits(monkeypatch):
    def file(index, title):
        return {"index": index, "title": title,
                "imageinfo": [{"thumburl": f"u{index}", "descriptionurl": f"s{index}"}]}

    asked = []

    def library(query):
        asked.append(query)
        if query != "salmon dish":
            return {}
        return {"query": {"pages": {"1": file(1, "File:Christmas market.jpg"),
                                    "2": file(2, "File:Salmon dish 2.jpg")}}}

    monkeypatch.setattr(visuals, "search_wikipedia", lambda query: {})
    monkeypatch.setattr(visuals, "search_commons", library)
    assert visuals.find_dish_photo("Pan-seared salmon with lemon zucchini", ["Salmon"]) == ("u2", "Salmon dish 2", "s2")
    assert asked == ["Pan-seared salmon", "salmon dish"]


def test_busy_search_is_an_error_not_a_missing_photo(monkeypatch):
    import pytest

    monkeypatch.setattr(visuals, "search_wikipedia", lambda query: {})
    monkeypatch.setattr(visuals, "search_commons", lambda query: {"error": {"code": "too-busy"}})
    with pytest.raises(RuntimeError):
        visuals.find_dish_photo("salmon")
