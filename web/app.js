const $ = (selector) => document.querySelector(selector);

// Builds an element. Text is always added as text, never as HTML.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

const load = (key) => { try { return JSON.parse(localStorage.getItem(key)) || []; } catch { return []; } };
const save = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage off */ } };
let grocery = load("grocery");
let eaten = load("eaten");
let favourites = load("favourites");

// Sample recipes shown before you upload anything. Figures are estimates.
const IDEAS = [
  { name: "Grilled Chicken Bowl", image: "m-chicken", kcal: 550, protein_g: 32, carbs_g: 55, fat_g: 22, vitamins: ["Vitamin B3 12 mg", "Vitamin B6 0.9 mg", "Vitamin C 20 mg", "Vitamin K 60 µg"],
    minutes: 15, tags: ["Lunch", "Dinner", "High Protein"],
    ingredients: ["chicken breast", "quinoa", "lettuce", "cherry tomatoes", "olive oil"],
    steps: ["Cook the quinoa as the packet says.", "Slice the chicken thinly, season and grill until cooked right through with no pink.", "Serve over the quinoa with salad and a little oil."] },
  { name: "Salmon & Quinoa", image: "m-salmon", kcal: 620, protein_g: 38, carbs_g: 45, fat_g: 32, vitamins: ["Vitamin D 12 µg", "Vitamin B12 4 µg", "Vitamin B6 1 mg", "Vitamin C 15 mg"],
    minutes: 20, tags: ["Dinner", "High Protein"],
    ingredients: ["salmon fillet", "quinoa", "cucumber", "lemon", "parsley"],
    steps: ["Cook the quinoa.", "Pan-fry the salmon skin side down, then turn and cook until it flakes easily.", "Toss the quinoa with chopped cucumber, parsley and lemon and put the salmon on top."] },
  { name: "Chicken Biryani (Healthy)", image: "m-biryani", kcal: 580, protein_g: 34, carbs_g: 70, fat_g: 18, vitamins: ["Vitamin B3 11 mg", "Vitamin B6 0.8 mg", "Vitamin B12 0.6 µg"],
    minutes: 25, tags: ["Lunch", "Dinner", "High Protein"],
    ingredients: ["chicken breast", "basmati rice", "yoghurt", "onion", "biryani masala"],
    steps: ["Mix the chicken pieces with yoghurt and masala.", "Fry the onion, add the chicken and cook until no pink remains.", "Add rinsed rice and water, cover and simmer until the rice is tender."] },
  { name: "Veggie Stir Fry", image: "m-veg", kcal: 420, protein_g: 18, carbs_g: 38, fat_g: 22, vitamins: ["Vitamin A 500 µg", "Vitamin C 120 mg", "Vitamin K 90 µg"],
    minutes: 15, tags: ["Lunch", "Dinner", "Low Calorie"],
    ingredients: ["tofu", "bell peppers", "broccoli", "carrot", "soy sauce"],
    steps: ["Brown the tofu in a hot pan.", "Add the vegetables and stir-fry until just tender.", "Add soy sauce and toss."] },
  { name: "Egg White Omelette", image: "m-egg", kcal: 310, protein_g: 26, carbs_g: 8, fat_g: 19, vitamins: ["Vitamin A 350 µg", "Vitamin K 150 µg", "Vitamin B2 0.7 mg"],
    minutes: 10, tags: ["Breakfast", "Snacks", "Low Calorie", "High Protein"],
    ingredients: ["egg whites", "spinach", "cheese", "cherry tomatoes"],
    steps: ["Whisk the egg whites.", "Pour into a lightly oiled pan and add spinach and cheese.", "Fold when set and serve with tomatoes."] },
];
const TABS = ["All", "Breakfast", "Lunch", "Dinner", "Snacks", "High Protein", "Low Calorie"];
let tab = "All";

function toast(message) {
  $("#toast").textContent = message;
  $("#toast").classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $("#toast").classList.remove("show"), 2500);
}

function card(recipe) {
  const picture = recipe.image
    ? el("img", { className: "pic", src: `/static/img/${recipe.image}.jpg`, alt: recipe.name })
    : el("div", { className: "pic" }, "🍽️");
  const heart = el("button", { type: "button", className: "heart", ariaLabel: "Favourite" }, favourites.includes(recipe.name) ? "♥" : "♡");
  heart.onclick = (event) => {
    event.stopPropagation();
    favourites = favourites.includes(recipe.name) ? favourites.filter((n) => n !== recipe.name) : [...favourites, recipe.name];
    heart.textContent = favourites.includes(recipe.name) ? "♥" : "♡";
    save("favourites", favourites);
  };
  const node = el("article", { className: "card", tabIndex: 0 }, picture, heart,
    el("h4", {}, recipe.name),
    el("div", { className: "facts" },
      el("span", {}, `♡ ${recipe.kcal} kcal`), el("span", {}, `⏱ ${recipe.minutes} min`)),
    el("div", { className: "facts" },
      el("span", {}, `Protein ${recipe.protein_g}g`), el("span", {}, `Carbs ${recipe.carbs_g}g`), el("span", {}, `Fat ${recipe.fat_g}g`)));
  node.onclick = () => openRecipe(recipe);
  node.onkeydown = (event) => { if (event.key === "Enter" && event.target === node) openRecipe(recipe); };
  // Recipes from the AI get a photo of a similar dish.
  if (!recipe.image) {
    findPhoto(recipe).then((photo) => {
      if (photo.image) node.querySelector(".pic").replaceWith(el("img", { className: "pic", src: photo.image, alt: `A similar dish: ${photo.title}` }));
    });
  }
  return node;
}

const photos = {};
function findPhoto(recipe) {
  const query = new URLSearchParams([["dish", recipe.dish], ...(recipe.similar_dishes || []).map((name) => ["also", name])]).toString();
  photos[query] ??= fetch("/api/photo?" + query).then((r) => r.json()).catch(() => ({}));
  return photos[query];
}

function openRecipe(recipe) {
  const body = $("#modal-body");
  const picture = el("div");
  const items = recipe.ingredients || [...recipe.uses, ...recipe.staples, ...recipe.to_buy];
  const shopping = recipe.ingredients || recipe.shopping;
  const add = el("button", { type: "button", className: "button" }, "Add to grocery list");
  add.disabled = !shopping.length;
  add.onclick = () => { shopping.forEach(addGrocery); toast("Added to your grocery list."); };
  const ate = el("button", { type: "button", className: "button solid" }, "I ate this today");
  ate.onclick = () => {
    eaten.push({ name: recipe.name, kcal: recipe.kcal, protein: recipe.protein_g, carbs: recipe.carbs_g, fat: recipe.fat_g, vitamins: recipe.vitamins, day: new Date().toDateString() });
    save("eaten", eaten);
    drawNutrition();
    toast("Added to today's nutrition.");
  };
  // filter(Boolean) drops the parts a sample recipe doesn't have.
  body.replaceChildren(...[
    el("h2", {}, recipe.name),
    el("p", {}, `${recipe.minutes} min · per serving, estimated`),
    el("div", { className: "macros" }, ...[["kcal", recipe.kcal], ["protein", `${recipe.protein_g}g`], ["carbs", `${recipe.carbs_g}g`], ["fat", `${recipe.fat_g}g`]]
      .map(([label, value]) => el("span", {}, el("b", {}, String(value)), label))),
    el("p", {}, el("b", {}, "Vitamins: "), recipe.vitamins.join(" · ") || "none listed"),
    recipe.looks_like ? el("p", {}, el("b", {}, "What it should look like: "), recipe.looks_like) : null,
    picture,
    el("h4", {}, "Ingredients"), el("ul", { className: "body-list" }, ...items.map((i) => el("li", {}, i))),
    el("h4", {}, "Method"), el("ol", {}, ...recipe.steps.map((s) => el("li", {}, s))),
    recipe.to_buy ? el("p", {}, el("b", {}, "To buy: "), recipe.shopping.join(", ") || "nothing") : null,
    el("p", { className: "small" }, "Check ingredients against your allergies before cooking."),
    el("div", { className: "buttons" }, add, ate),
  ].filter(Boolean));

  if (recipe.image) {
    picture.append(el("img", { src: `/static/img/${recipe.image}.jpg`, alt: recipe.name }));
  } else {
    picture.textContent = "Finding a photo...";
    findPhoto(recipe).then((photo) => {
      if (!photo.image) { picture.textContent = "No photo found for this dish."; return; }
      picture.replaceChildren(
        el("img", { src: photo.image, alt: photo.title }),
        el("p", { className: "small" }, `A similar dish (${photo.title}), not this exact recipe. `,
          el("a", { href: photo.source, target: "_blank", rel: "noopener" }, "Photo source")));
    });
  }
  $("#modal").showModal();
}

function drawIdeas() {
  const term = $("#search").value.trim().toLowerCase();
  const shown = IDEAS.filter((r) => (tab === "All" || r.tags.includes(tab)) && (r.name + " " + r.ingredients.join(" ")).toLowerCase().includes(term));
  $("#ideas-cards").replaceChildren(...(shown.length ? shown.map(card) : [el("p", {}, "No recipes match.")]));
  $("#tabs").replaceChildren(...TABS.map((name) => {
    const button = el("button", { type: "button", className: name === tab ? "on" : "" }, name);
    button.onclick = () => { tab = name; drawIdeas(); };
    return button;
  }));
}

function addGrocery(name) {
  if (!grocery.some((g) => g.name.toLowerCase() === name.toLowerCase())) grocery.push({ name, done: false });
  drawGrocery();
}

function drawGrocery() {
  save("grocery", grocery);
  const rows = grocery.map((item, index) => {
    const tick = el("input", { type: "checkbox", checked: item.done });
    tick.onchange = () => { item.done = tick.checked; drawGrocery(); };
    const remove = el("button", { type: "button" }, "Remove");
    remove.onclick = () => { grocery.splice(index, 1); drawGrocery(); };
    return el("li", { className: item.done ? "done" : "" }, el("label", {}, tick, " ", el("span", {}, item.name)), remove);
  });
  $("#grocery-list").replaceChildren(...(rows.length ? rows : [el("li", {}, "Nothing on your list yet.")]));
}

function drawNutrition() {
  const today = eaten.filter((e) => e.day === new Date().toDateString());
  $("#total-kcal").textContent = today.reduce((sum, e) => sum + e.kcal, 0);
  $("#total-protein").textContent = today.reduce((sum, e) => sum + e.protein, 0);
  // Entries saved before carbs and fat were added count as zero.
  $("#total-carbs").textContent = today.reduce((sum, e) => sum + (e.carbs || 0), 0);
  $("#total-fat").textContent = today.reduce((sum, e) => sum + (e.fat || 0), 0);
  const names = today.flatMap((e) => e.vitamins || []).map((v) => v.replace(/\s+[\d.,]+\s*\D*$/, ""));
  $("#total-vitamins").textContent = names.length ? "Vitamins from: " + [...new Set(names)].join(", ") : "";
  $("#eaten").replaceChildren(...today.map((entry) => {
    const remove = el("button", { type: "button" }, "Remove");
    remove.onclick = () => { eaten.splice(eaten.indexOf(entry), 1); save("eaten", eaten); drawNutrition(); };
    return el("li", {}, el("span", {}, `${entry.name} · ${entry.kcal} kcal`), remove);
  }));
}

// Calls the server and turns failures into readable messages.
async function call(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work.");
  return data;
}

async function busy(button, message, work) {
  button.disabled = true;
  $("#status").textContent = message;
  try { await work(); } catch (error) { $("#status").textContent = error.message; }
  button.disabled = false;
}

$("#photo").onchange = () => {
  const file = $("#photo").files[0];
  if (!file) return;
  $("#preview").src = URL.createObjectURL(file);
  $("#preview").hidden = false;
  $("#drop-text").hidden = true;
  $("#find").disabled = false;
  $("#list").value = "";
  $("#results").replaceChildren();
};

$("#find").onclick = () => busy($("#find"), "Looking at your photo...", async () => {
  const form = new FormData();
  form.append("photo", $("#photo").files[0]);
  const data = await call("/api/ingredients", { method: "POST", body: form });
  $("#list").value = data.items.join("\n");
  $("#results").replaceChildren();
  $("#status").textContent = data.items.length ? "Check the list, then click Suggest recipes." : "No food found. Try another photo.";
});

$("#suggest").onclick = () => busy($("#suggest"), "Cooking up ideas...", async () => {
  $("#results").replaceChildren();
  const split = (text, by) => text.split(by).map((s) => s.trim()).filter(Boolean);
  const data = await call("/api/recipes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ingredients: split($("#list").value, "\n"), goal: $("#goal").value, diet: $("#diet").value, allergies: split($("#allergies").value, ",") }),
  });
  $("#results").replaceChildren(...data.recipes.map(card));
  $("#status").textContent = data.recipes.length ? "Click a recipe to see the method and the finished dish." : "No recipe passed the checks. Add more ingredients and try again.";
});

// Old recipes must not stay on screen after the list or restrictions change.
["#list", "#goal", "#diet", "#allergies"].forEach((id) => $(id).addEventListener("input", () => $("#results").replaceChildren()));

document.querySelectorAll("#goals button").forEach((button) => {
  button.onclick = () => {
    $("#goal").value = button.dataset.goal;
    $("#results").replaceChildren();
    document.querySelectorAll("#goals button").forEach((b) => b.classList.toggle("on", b === button));
    toast(`Goal set: ${button.textContent.trim().replace(/^\W+/u, "")}`);
  };
});
document.querySelectorAll("[data-soon]").forEach((button) => { button.onclick = () => toast(button.dataset.soon); });
document.querySelectorAll("nav a").forEach((link) => link.addEventListener("click", () => {
  document.querySelectorAll("nav a").forEach((other) => other.classList.toggle("on", other === link));
}));
$("#search-button").onclick = () => { $("#search").hidden = !$("#search").hidden; if (!$("#search").hidden) $("#search").focus(); };
$("#search").oninput = () => { tab = "All"; drawIdeas(); $("#ideas").scrollIntoView(); };
$("#more").onclick = () => { $("#planner").scrollIntoView(); toast("Upload a photo to get more recipes."); };
$("#grocery-form").onsubmit = (event) => {
  event.preventDefault();
  const input = event.target.querySelector("input");
  if (input.value.trim()) addGrocery(input.value.trim());
  input.value = "";
};
$("#how").onclick = () => {
  $("#modal-body").replaceChildren(el("h2", {}, "How it works"), el("ol", {},
    el("li", {}, "Upload a photo of your fridge or food."),
    el("li", {}, "Correct the ingredient list."),
    el("li", {}, "Pick a goal, diet and allergies."),
    el("li", {}, "Get recipes, a grocery list and nutrition estimates.")));
  $("#modal").showModal();
};
$("#modal .close").onclick = () => $("#modal").close();

drawIdeas();
drawGrocery();
drawNutrition();
