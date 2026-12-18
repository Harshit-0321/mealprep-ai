"""The food background and the photos of finished dishes."""
import base64
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

OWN_BACKGROUND = Path(__file__).with_name("assets") / "background.jpg"
FOODS = ["🥕", "🍎", "🍗", "🥦", "🍌", "🐟", "🍅", "🍇", "🥩", "🌽", "🍓", "🍤", "🍆", "🍊", "🥚", "🧀"]


def _pattern():
    """A repeating tile of vegetables, fruit and non-veg food."""
    icons = []
    for n, food in enumerate(FOODS):
        row, column = divmod(n, 4)
        x = column * 110 + (55 if row % 2 else 10)
        icons.append(f'<text x="{x}" y="{row * 110 + 70}" font-size="54">{food}</text>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="440" height="440">'
           '<rect width="440" height="440" fill="#fff6e5"/>' + "".join(icons) + "</svg>")
    return "data:image/svg+xml," + urllib.parse.quote(svg)


def background_style():
    """CSS for the page. Put your own photo in assets/background.jpg to use it instead."""
    if OWN_BACKGROUND.exists():
        data = base64.b64encode(OWN_BACKGROUND.read_bytes()).decode("ascii")
        image, size = "data:image/jpeg;base64," + data, "cover"
    else:
        image, size = _pattern(), "440px"
    return f"""<style>
[data-testid="stApp"] {{
    background-image: url("{image}");
    background-size: {size};
    background-attachment: fixed;
}}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMainBlockContainer"] {{
    background: rgba(255, 255, 255, 0.94);
    border-radius: 18px;
    margin-top: 3rem;
    margin-bottom: 3rem;
    padding: 2rem;
}}
</style>"""


MEAT = {"seafood", "chicken", "pork", "beef", "lamb", "fish", "prawn", "shrimp", "bacon", "ham", "meat"}

# A result must describe itself as food, so that "Rice Bowl" can't match a person called Rice.
FOOD = {"dish", "dishe", "food", "cuisine", "soup", "salad", "stew", "curry", "dessert", "bread", "snack",
        "meal", "sauce", "noodle", "pasta", "sandwich", "dumpling", "pancake", "cooked", "cooking"}


def _words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", text.lower())}


def _kind(title):
    """The last word of a page title says what it is: "Curry puff" is a puff, not a curry."""
    words = re.findall(r"[a-z]{3,}", re.sub(r"\(.*?\)", "", title.lower()))
    return {words[-1].rstrip("s")} if words else set()


def _main(dish):
    """The dish without its side: "eggs with tomatoes" is about the eggs."""
    return re.split(r"\s+(?:with|and)\s+", dish.strip())[0]


def pick_photo(reply, dish):
    """Choose the best search result that has a photo and matches the dish name."""
    pages = reply.get("query", {}).get("pages", {}).values()
    for page in sorted(pages, key=lambda p: p.get("index", 99)):
        image = page.get("thumbnail", {}).get("source")
        if image and page.get("pageimage") and _kind(page["title"]) & _kind(_main(dish)):
            if not _words(page.get("description", "")) & FOOD:
                continue
            # Don't show a meat or fish photo for a dish that doesn't mention any.
            if _words(page["pageimage"].replace("_", " ")) & MEAT and not _words(dish) & MEAT:
                continue
            source = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(page["pageimage"])
            return image, page["title"], source
    return None


def _search(site, params):
    """One search on a Wikimedia site. Only the dish name is sent."""
    params = urllib.parse.urlencode({"action": "query", "format": "json", **params})
    request = urllib.request.Request(
        f"https://{site}/w/api.php?" + params,
        headers={"User-Agent": "FridgeMealPlanner/1.0 (student portfolio project)"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def search_wikipedia(query):
    return _search("en.wikipedia.org", {
        "generator": "search", "gsrsearch": query, "gsrlimit": 5,
        "prop": "pageimages|description", "piprop": "thumbnail|name",
        "pithumbsize": 800, "pilicense": "free"})


def search_commons(query):
    """The Wikimedia photo library. All its files are free to reuse, with credit."""
    return _search("commons.wikimedia.org", {
        "generator": "search", "gsrsearch": query + " filetype:bitmap", "gsrnamespace": 6,
        "gsrlimit": 8, "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 800})


def pick_file(reply, kind, dish):
    """The best library photo whose file name says it shows this kind of food."""
    pages = reply.get("query", {}).get("pages", {}).values()
    for page in sorted(pages, key=lambda p: p.get("index", 99)):
        title = page["title"].removeprefix("File:").rsplit(".", 1)[0].replace("_", " ")
        info = (page.get("imageinfo") or [{}])[0]
        if not info.get("thumburl") or not _words(title) & kind:
            continue
        if _words(title) & MEAT and not _words(dish) & MEAT:
            continue
        return info["thumburl"], title, info["descriptionurl"]
    return None


def photo_queries(dish, also=()):
    """The names to try, most exact first. Long made-up names often match nothing."""
    # Don't cut further: "sweet potato" alone finds sweet potato pie for a savoury dish.
    names = [dish, *also, _main(dish)]
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))


def find_dish_photo(dish, also=()):
    """Return a freely licensed photo for the dish or one like it, or None.

    Wikipedia's dish articles come first. The much bigger photo library is the backup.
    """
    busy = False
    for query in photo_queries(dish, also):
        reply = search_wikipedia(query)
        busy = busy or "error" in reply
        found = pick_photo(reply, query)
        if found:
            return found
    main = _main(dish)
    kind = _kind(main)
    for query in [main, *(f"{word} dish" for word in kind)]:
        reply = search_commons(query)
        busy = busy or "error" in reply
        found = pick_file(reply, kind, dish)
        if found:
            return found
    if busy:
        # Raise so the server does not remember "no photo" for this dish.
        raise RuntimeError("Wikimedia search was busy")
    return None
