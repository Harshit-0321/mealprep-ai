"""The web server: serves the page and connects it to the agents.

Run:  .venv\\Scripts\\python server.py
"""
import functools
import threading
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import agents
import llm
import visuals

WEB = Path(__file__).with_name("web")
PORT = 8600

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.mount("/static", StaticFiles(directory=WEB), name="static")


class Request(BaseModel):
    ingredients: list[str]
    goal: str = ""
    diet: str = "no restriction"
    allergies: list[str] = []


def explain(error):
    """Turn a failed AI call into a message people can act on."""
    text = str(error)
    if "429" in text or "RESOURCE_EXHAUSTED" in text:
        return HTTPException(429, "Free-tier limit reached. Wait a while, or check your limits in AI Studio.")
    if isinstance(error, llm.SetupError):
        return HTTPException(400, text)
    print("AI step failed:", repr(error))
    return HTTPException(502, "The AI step did not work. The black window shows the details.")


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


@app.post("/api/ingredients")
def ingredients(photo: UploadFile):
    raw = photo.file.read(20_000_001)
    if len(raw) > 20_000_000:
        raise HTTPException(413, "That photo is too big (20 MB limit).")
    try:
        return {"items": agents.find_ingredients(raw)}
    except Exception as error:
        raise explain(error)


@app.post("/api/recipes")
def recipes(request: Request):
    if not request.ingredients:
        raise HTTPException(400, "Add at least one ingredient.")
    try:
        found = agents.suggest_recipes(request.ingredients, request.diet, request.allergies, request.goal)
    except Exception as error:
        raise explain(error)
    return {"recipes": [dict(r.model_dump(), shopping=agents.shopping_list(r, request.ingredients))
                        for r in found]}


@functools.lru_cache(maxsize=200)
def cached_photo(dish, also):
    return visuals.find_dish_photo(dish, also)


@app.get("/api/photo")
def photo(dish: str, also: list[str] = Query([])):
    try:
        found = cached_photo(dish[:80], tuple(name[:80] for name in also[:3]))
    except Exception:
        found = None
    return dict(zip(("image", "title", "source"), found)) if found else {}


if __name__ == "__main__":
    import uvicorn

    threading.Timer(2, webbrowser.open, [f"http://localhost:{PORT}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT)
