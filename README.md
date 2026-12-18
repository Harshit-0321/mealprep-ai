# MealPrep AI – Fridge Meal Planner

A multi-agent web app. Upload a photo of your fridge or a plate of food, correct the ingredient list, and get three recipes, a grocery list and an estimated nutrition breakdown (calories, protein, carbs, fat and vitamins).

Built with Python, LangGraph, the Gemini API (free tier), FastAPI and a plain HTML/CSS/JavaScript front end.

## How it works

| Agent | Job | Uses AI? |
|---|---|---|
| Vision | Lists the ingredients it sees in the photo | Yes (Gemini, multimodal) |
| Chef | Suggests three recipes from the confirmed ingredients | Yes |
| Checker | Rejects recipes with missing ingredients or diet/allergy problems and sends them back to the chef | Rules, plus AI for diet and allergies |
| Shopping | Lists what is still missing | No |

LangGraph runs the chef and checker loop, with up to three attempts before it returns the best result. Model answers use structured output validated with Pydantic, so the app always receives a predictable format. Recipe photos are looked up from Wikipedia and Wikimedia Commons.

## Run it (Windows)

1. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. In the project folder, create a file named `.env` containing `GEMINI_API_KEY=your_key` (see `.env.example`). Never commit this file; it is already in `.gitignore`.
3. Double-click `run.bat`, or run `.\run.bat` in a terminal. It creates a virtual environment, installs the packages and starts the server.
4. Open <http://localhost:8600>.

On macOS or Linux: `python -m venv .venv`, activate it, `pip install -r requirements.txt`, then `python server.py`.

## Tests

```
pip install pytest
pytest
```

The tests cover the agent logic (checker rules, nutrition and vitamin validation and the retry loop) without calling the Gemini API.

`evaluate.py` measures how well the vision agent reads your own photos. Put photos in `eval/photos/`, list what is really in each one in `eval/expected.csv`, then run it.

## Project layout

```
server.py      FastAPI server (serves the web page and the API)
agents.py      Vision, chef, checker and shopping agents, plus the LangGraph loop
llm.py         Gemini API client
visuals.py     Dish photo lookup (Wikipedia / Wikimedia Commons)
web/           HTML, CSS and JavaScript front end
tests/         pytest tests
app.py         Earlier Streamlit version, kept as a backup
```

## Limits

- Photos hide things and the model can be wrong, so check the ingredient list. Always check allergens and freshness yourself.
- Nutrition values are estimates, not medical advice.
- Some dish photos are a close match, not the exact dish.
- With the free Gemini API tier, Google may use what you send to improve its products.

## About this project

Built as a personal project using AI-assisted development (Claude).
