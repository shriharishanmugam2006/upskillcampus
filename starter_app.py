from flask import Flask, render_template_string, request

app = Flask(__name__)

# Sample data: edit this list to add your own parts. Prices are in rupees.
PARTS = [
    {"id": 1, "name": "Front brake pads", "category": "Brakes", "brand": "Bosch", "price": 1450},
    {"id": 2, "name": "Brake disc", "category": "Brakes", "brand": "Brembo", "price": 3200},
    {"id": 3, "name": "Engine oil filter", "category": "Engine", "brand": "Bosch", "price": 320},
    {"id": 4, "name": "Spark plug", "category": "Engine", "brand": "NGK", "price": 240},
    {"id": 5, "name": "Air filter", "category": "Engine", "brand": "Mann", "price": 560},
    {"id": 6, "name": "Headlight bulb H4", "category": "Electrical", "brand": "Philips", "price": 380},
    {"id": 7, "name": "Car battery 35Ah", "category": "Electrical", "brand": "Exide", "price": 4600},
    {"id": 8, "name": "Front shock absorber", "category": "Suspension", "brand": "Monroe", "price": 2750},
]

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Auto Parts Store</title>
<style>
body{margin:0;font:16px/1.5 system-ui,sans-serif;background:#eef1f3;color:#18232c}
header{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;background:#18232c;color:#fff;border-bottom:6px solid #f2b705}
header a{color:#fff} h1{font-size:1.3rem;margin:0}
main{max-width:720px;margin:auto;padding:16px}
form{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
input,select,button{font:inherit;padding:8px;border:1px solid #8a98a3;border-radius:4px}
input{flex:1 1 100%} button{background:#f2b705;border-color:#c99700;color:#18232c}
ul{list-style:none;padding:0}
li{display:flex;gap:12px;align-items:center;justify-content:space-between;background:#fff;padding:12px;border-bottom:1px solid #d5dce1}
li div{flex:1} small{display:block;color:#566672}
</style>
</head>
<body>
<header><h1>Auto Parts Store</h1><a href="#cart">Cart (<span id="count">0</span>)</a></header>
<main>
<form method="get">
  <input name="q" value="{{ q }}" placeholder="Search parts" aria-label="Search parts">
  <select name="category" aria-label="Category"><option value="">All categories</option>
    {% for c in categories %}<option {% if c == category %}selected{% endif %}>{{ c }}</option>{% endfor %}</select>
  <select name="brand" aria-label="Brand"><option value="">All brands</option>
    {% for b in brands %}<option {% if b == brand %}selected{% endif %}>{{ b }}</option>{% endfor %}</select>
  <button>Search</button> <a href="/">Clear</a>
</form>
<ul>
{% for p in parts %}
  <li><div><strong>{{ p.name }}</strong><small>{{ p.brand }}, {{ p.category }}</small></div>
      <b>₹{{ p.price }}</b><button data-add="{{ p.id }}">Add to cart</button></li>
{% else %}
  <li>No parts match. Tap Clear to see everything.</li>
{% endfor %}
</ul>
<section id="cart"><h2>Your cart</h2><ul id="items"></ul><p>Total: ₹<span id="total">0</span></p></section>
</main>
<script>const PARTS = {{ all_parts|tojson }};</script>
<script>
let cart = {};
try { cart = JSON.parse(localStorage.getItem("cart")) || {}; } catch (e) {}

function draw() {
  const list = document.getElementById("items");
  list.innerHTML = "";
  let total = 0, count = 0;
  for (const [id, qty] of Object.entries(cart)) {
    const part = PARTS.find(p => p.id == id);
    if (!part) continue;
    total += part.price * qty;
    count += qty;
    const li = document.createElement("li");
    li.textContent = `${part.name} × ${qty} = ₹${part.price * qty} `;
    const remove = document.createElement("button");
    remove.textContent = "Remove one";
    remove.onclick = () => change(id, -1);
    li.append(remove);
    list.append(li);
  }
  if (!count) list.innerHTML = "<li>Your cart is empty.</li>";
  document.getElementById("total").textContent = total;
  document.getElementById("count").textContent = count;
}

function change(id, step) {
  cart[id] = (cart[id] || 0) + step;
  if (cart[id] <= 0) delete cart[id];
  try { localStorage.setItem("cart", JSON.stringify(cart)); } catch (e) {}
  draw();
}

document.querySelectorAll("[data-add]").forEach(b => b.onclick = () => change(b.dataset.add, 1));
draw();
</script>
</body>
</html>
"""

def find_parts(q="", category="", brand=""):
    q = q.strip().lower()
    return [p for p in PARTS
            if q in p["name"].lower()
            and category in ("", p["category"])
            and brand in ("", p["brand"])]

@app.route("/")
def home():
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    brand = request.args.get("brand", "")
    return render_template_string(
        PAGE, parts=find_parts(q, category, brand), all_parts=PARTS,
        q=q, category=category, brand=brand,
        categories=sorted({p["category"] for p in PARTS}),
        brands=sorted({p["brand"] for p in PARTS}))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
