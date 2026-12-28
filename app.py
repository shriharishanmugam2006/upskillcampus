"""Auto Parts Store: one-file Flask app. Payment is SIMULATED (no real money)."""
import os, secrets, sqlite3
from datetime import timedelta
from flask import Flask, request, session, redirect, abort, g, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

HERE = os.path.dirname(os.path.abspath(__file__))
keyfile = os.path.join(HERE, "secret.key")
if not os.path.exists(keyfile):
    with open(keyfile, "w") as f:
        f.write(secrets.token_hex(32))
app = Flask(__name__)
with open(keyfile) as f:
    app.secret_key = f.read()
app.permanent_session_lifetime = timedelta(days=30)
DB = os.path.join(HERE, "shop.db")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()

def setup():
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, password TEXT, admin INTEGER);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, make TEXT, price INTEGER, stock INTEGER);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, user_id INTEGER, address TEXT, items TEXT, total INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    if not con.execute("SELECT 1 FROM products").fetchone():
        con.executemany("INSERT INTO products(name,category,make,price,stock) VALUES(?,?,?,?,?)", [
            ("Front brake pads", "Brakes", "Maruti", 1200, 10),
            ("Car battery 35Ah", "Electrical", "Hyundai", 4500, 5),
            ("Tubeless tyre 14 inch", "Tyres", "Maruti", 3800, 12),
            ("Oil filter", "Engine", "Honda", 350, 30),
            ("LED headlight bulbs", "Lights", "Hyundai", 1500, 8),
            ("Tool kit", "Tools", "Any", 900, 15)])
    con.commit()
    con.close()

def user():
    return db().execute("SELECT * FROM users WHERE id=?", (session.get("uid"),)).fetchone()

@app.before_request
def csrf():
    session.setdefault("token", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("token") != session["token"]:
        abort(400)

BASE = """<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Auto Parts Store</title><style>
body{font-family:system-ui;max-width:40rem;margin:auto;padding:1rem;background:#eef1f4}
nav{background:#1c2430;border-bottom:6px solid #ffc400;padding:1rem}nav a{color:#fff;margin-right:.8rem}
input,select,button{font:inherit;padding:.5rem;margin:.2rem 0}button{background:#ffc400;border:0}
div.card{background:#fff;padding:1rem;margin:.5rem 0}</style>
<nav><a href="/">Shop</a><a href="/cart">Cart</a>{% if u %}<a href="/orders">My orders</a>
{% if u.admin %}<a href="/admin">Admin</a>{% endif %}<a href="/logout">Log out</a>
{% else %}<a href="/login">Log in</a><a href="/register">Register</a>{% endif %}</nav>
<p><b>{{ msg }}</b></p>"""

def page(body, **kw):
    kw.setdefault("msg", "")
    return render_template_string(BASE + body, u=user(), t=session["token"], **kw)

@app.route("/")
def home():
    q, make, cat = (request.args.get(k, "") for k in ("q", "make", "cat"))
    sql, args = "SELECT * FROM products WHERE name LIKE ?", [f"%{q}%"]
    if make:
        sql += " AND make IN (?,'Any')"; args.append(make)
    if cat:
        sql += " AND category=?"; args.append(cat)
    opts = lambda col: [r[0] for r in db().execute(f"SELECT DISTINCT {col} FROM products ORDER BY 1")]
    return page("""<form><input name=q value="{{q}}" placeholder="Search parts">
<select name=make><option value="">All makes</option>{% for m in makes if m!='Any' %}<option {{'selected' if m==make}}>{{m}}</option>{% endfor %}</select>
<select name=cat><option value="">All categories</option>{% for c in cats %}<option {{'selected' if c==cat}}>{{c}}</option>{% endfor %}</select>
<button>Search</button></form>
{% for p in items %}<div class=card><h3>{{p.name}}</h3>{{p.category}}. Fits: {{p.make}}. Stock: {{p.stock}}
<form method=post action="/add/{{p.id}}"><input type=hidden name=token value="{{t}}">₹{{p.price}} <button>Add to cart</button></form></div>
{% else %}<p>No parts found.</p>{% endfor %}""",
        items=db().execute(sql, args).fetchall(), q=q, make=make, cat=cat, makes=opts("make"), cats=opts("category"))

def cart_items():
    items = []
    for pid, qty in session.get("cart", {}).items():
        p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if p:
            items.append((p, qty))
    return items, sum(p["price"] * n for p, n in items)

@app.post("/add/<int:pid>")
def add(pid):
    p = db().execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
    if p and p["stock"] > 0:
        cart = session.get("cart", {})
        cart[str(pid)] = min(cart.get(str(pid), 0) + 1, p["stock"])
        session["cart"] = cart
        session.permanent = True
    return redirect("/cart")

@app.post("/remove/<int:pid>")
def remove(pid):
    cart = session.get("cart", {})
    cart.pop(str(pid), None)
    session["cart"] = cart
    return redirect("/cart")

@app.route("/cart")
def cart():
    items, total = cart_items()
    return page("""<h2>Cart</h2>{% for p,n in items %}<div class=card>{{p.name}}: {{n}} × ₹{{p.price}}
<form method=post action="/remove/{{p.id}}"><input type=hidden name=token value="{{t}}"><button>Remove</button></form></div>{% endfor %}
{% if items %}<h3>Total: ₹{{total}}</h3><a href="/checkout">Checkout</a>{% else %}<p>Cart is empty.</p>{% endif %}""",
        items=items, total=total)

@app.route("/register", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def auth():
    new, msg = request.path == "/register", ""
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        pw = request.form["password"]
        row = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if new and (row or len(pw) < 8 or "@" not in email):
            msg = "Use a new email and a password of 8+ characters."
        elif not new and not (row and check_password_hash(row["password"], pw)):
            msg = "Wrong email or password."
        else:
            if new:  # the very first account becomes the admin
                first = not db().execute("SELECT 1 FROM users").fetchone()
                uid = db().execute("INSERT INTO users(email,password,admin) VALUES(?,?,?)",
                                   (email, generate_password_hash(pw), int(first))).lastrowid
                db().commit()
            else:
                uid = row["id"]
            session["uid"] = uid
            return redirect("/")
    return page("""<h2>{{title}}</h2><form method=post><input type=hidden name=token value="{{t}}">
<input name=email type=email placeholder=Email required><br>
<input name=password type=password placeholder=Password required><br><button>{{title}}</button></form>""",
        title="Register" if new else "Log in", msg=msg)

@app.route("/logout")
def logout():
    session.pop("uid", None)
    return redirect("/")

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    u = user()
    if not u:
        return redirect("/login")
    items, total = cart_items()
    if not items:
        return redirect("/cart")
    msg = ""
    if request.method == "POST":
        address = request.form["address"].strip()
        if not address:
            msg = "Enter a delivery address."
        elif any(n > p["stock"] for p, n in items):
            msg = "Not enough stock. Please update your cart."
        else:
            for p, n in items:
                db().execute("UPDATE products SET stock=stock-? WHERE id=?", (n, p["id"]))
            db().execute("INSERT INTO orders(user_id,address,items,total) VALUES(?,?,?,?)",
                (u["id"], address, ", ".join(f"{p['name']} x{n}" for p, n in items), total))
            db().commit()
            session["cart"] = {}
            return redirect("/orders")
    return page("""<h2>Checkout: ₹{{total}}</h2><p>Test mode: no real payment is taken. Do not enter card details.</p>
<form method=post><input type=hidden name=token value="{{t}}"><input name=address placeholder="Delivery address" required>
<button>Pay (test)</button></form>""", total=total, msg=msg)

@app.route("/orders")
def orders():
    u = user()
    if not u:
        return redirect("/login")
    rows = db().execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    return page("""<h2>My orders</h2>{% for o in rows %}<div class=card>Order {{o.id}} ({{o.created}} UTC)<br>{{o['items']}}<br>
₹{{o.total}} to {{o.address}}</div>{% else %}<p>No orders yet.</p>{% endfor %}""", rows=rows)

@app.route("/admin", methods=["GET", "POST"])
def admin():
    u = user()
    if not u or not u["admin"]:
        abort(403)
    msg = ""
    if request.method == "POST":
        f = request.form
        try:
            vals = [f["name"].strip(), f["category"].strip(), f["make"].strip(), int(f["price"]), int(f["stock"])]
            if not all(vals[:3]) or vals[3] <= 0 or vals[4] < 0:
                raise ValueError
            if f.get("id"):
                db().execute("UPDATE products SET name=?,category=?,make=?,price=?,stock=? WHERE id=?", vals + [f["id"]])
            else:
                db().execute("INSERT INTO products(name,category,make,price,stock) VALUES(?,?,?,?,?)", vals)
            db().commit()
            msg = "Saved."
        except ValueError:
            msg = "Check the values entered."
    rows = db().execute("SELECT * FROM products").fetchall()
    return page("""<h2>Admin: products</h2>{% for p in rows + [{}] %}<form method=post class=card>
<input type=hidden name=token value="{{t}}"><input type=hidden name=id value="{{p.id}}">
{% for k in ['name','category','make','price','stock'] %}<input name={{k}} placeholder={{k}} value="{{p[k]}}" required>{% endfor %}
<button>{{'Update' if p.id else 'Add new'}}</button></form>{% endfor %}""", rows=rows, msg=msg)

setup()
if __name__ == "__main__":
    app.run(port=5000)
