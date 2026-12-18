import hashlib

import streamlit as st

import agents
import visuals

st.set_page_config(page_title="Fridge Meal Planner", page_icon="🥗")
st.markdown(visuals.background_style(), unsafe_allow_html=True)
st.title("Fridge Meal Planner")
st.warning("AI can be wrong. Check labels for allergens and check food is fresh before eating.")


@st.cache_data(ttl=86400, show_spinner="Finding a photo...")
def dish_photo(dish):
    return visuals.find_dish_photo(dish)


def show_expected_result(recipe):
    st.write("**What it should look like:** " + recipe.looks_like)
    try:
        photo = dish_photo(recipe.dish)
    except Exception:
        photo = None
    if photo:
        image, title, page = photo
        st.image(image, width=500)
        st.caption(f"A similar dish ({title}), not this exact recipe, so ingredients may differ. "
                   f"[Photo source]({page})")
    else:
        st.caption("No photo found for this dish.")


def run(label, work):
    """Run an AI step and show a readable message if it fails."""
    try:
        with st.spinner(label):
            return work()
    except Exception as error:
        if "429" in str(error) or "RESOURCE_EXHAUSTED" in str(error):
            st.error("Free-tier limit reached. Wait a while, or check your limits in AI Studio.")
        else:
            st.error(f"That did not work: {error}")
        return None


photo = st.file_uploader("1. Upload a fridge photo", type=["jpg", "jpeg", "png", "webp"])
if photo:
    raw = photo.getvalue()
    photo_id = hashlib.sha256(raw).hexdigest()
    if st.session_state.get("photo_id") != photo_id:
        st.session_state.clear()
        st.session_state.photo_id = photo_id
    st.image(raw, width=400)
    if st.button("Find ingredients"):
        items = run("Looking in your fridge...", lambda: agents.find_ingredients(raw))
        if items is not None:
            st.session_state.listed = "\n".join(items)
            st.session_state.pop("recipes", None)

if "listed" in st.session_state:
    listed = st.text_area("2. Fix the list (one item per line)", key="listed", height=220)
    ingredients = [line.strip() for line in listed.splitlines() if line.strip()]
    diet = st.selectbox("Diet", ["no restriction", "vegetarian", "vegan", "pescatarian", "halal", "gluten free"])
    typed = st.text_input("Allergies (separate with commas)")
    allergies = [a.strip() for a in typed.split(",") if a.strip()]

    # Old recipes must not stay on screen after the list or restrictions change.
    choices = (listed, diet, typed)
    if st.session_state.get("made_for") != choices:
        st.session_state.pop("recipes", None)

    if st.button("Suggest recipes", disabled=not ingredients):
        recipes = run("Cooking up ideas...", lambda: agents.suggest_recipes(ingredients, diet, allergies))
        if recipes is not None:
            st.session_state.recipes = recipes
            st.session_state.made_for = choices

    if "recipes" in st.session_state:
        recipes = st.session_state.recipes
        if not recipes:
            st.info("No recipe passed the checks. Add more ingredients and try again.")
        else:
            names = [r.name for r in recipes]
            chosen = recipes[names.index(st.radio("3. Choose a recipe", names))]
            st.subheader(chosen.name)
            show_expected_result(chosen)
            st.write("**From your fridge:** " + ", ".join(chosen.uses))
            for number, step in enumerate(chosen.steps, 1):
                st.write(f"{number}. {step}")
            st.subheader("Shopping list")
            to_buy = agents.shopping_list(chosen, ingredients)
            st.write("\n".join(f"- {item}" for item in to_buy) if to_buy else "Nothing to buy.")
