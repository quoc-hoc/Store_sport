# server_flask.py
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import os
from datetime import datetime, timedelta, timezone
from functools import wraps
from sqlalchemy import or_

# ================= App & Config =================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret-key")
CORS(app)

DB_DIR = os.path.join(BASE_DIR, "database")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "shop.db")

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + DB_PATH
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# =============== Timezone (VN, không cần tzdata) ===============
VN_OFFSET = timedelta(hours=7)

def to_vn_timestr(dt_obj_or_str):
    """Trả về chuỗi giờ Việt Nam 'dd/mm/YYYY HH:MM' từ UTC trong DB."""
    dt = dt_obj_or_str
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt)
        except Exception:
            dt = datetime.utcnow()
    if not isinstance(dt, datetime):
        dt = datetime.utcnow()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    vn = dt.astimezone(timezone.utc) + VN_OFFSET
    return vn.strftime("%d/%m/%Y %H:%M")

# =================== Models ===================
class User(db.Model):
    __tablename__ = "users"
    id       = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    phone    = db.Column(db.String(20), nullable=True)
    address  = db.Column(db.String(255), nullable=True)

class Product(db.Model):
    __tablename__ = "products"
    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(200), nullable=False)
    price       = db.Column(db.Float, nullable=False)
    old_price   = db.Column(db.Float, nullable=True)
    image       = db.Column(db.String(200), nullable=True)
    stock       = db.Column(db.Integer, default=0)
    description = db.Column(db.Text, nullable=True)
    sizes       = db.Column(db.String(200), nullable=True)   # "38,39,40,41,42"

class Order(db.Model):
    __tablename__ = "orders"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, nullable=True)
    total      = db.Column(db.Float, nullable=False)
    status     = db.Column(db.String(50), default="pending")
    created_at = db.Column(db.DateTime, default=lambda: datetime.utcnow())  # UTC

class OrderItem(db.Model):
    __tablename__ = "order_items"
    id         = db.Column(db.Integer, primary_key=True)
    order_id   = db.Column(db.Integer, nullable=False)
    product_id = db.Column(db.Integer, nullable=False)
    qty        = db.Column(db.Integer, nullable=False)
    price_each = db.Column(db.Float, nullable=False)
    size       = db.Column(db.String(20), nullable=True)

class Cart(db.Model):
    __tablename__ = "carts"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, unique=True, nullable=False)  # 1 user : 1 cart
    updated_at = db.Column(db.DateTime, default=lambda: datetime.utcnow(),
                           onupdate=lambda: datetime.utcnow())

class CartItem(db.Model):
    __tablename__ = "cart_items"
    id         = db.Column(db.Integer, primary_key=True)
    cart_id    = db.Column(db.Integer, nullable=False, index=True)
    product_id = db.Column(db.Integer, nullable=False)
    qty        = db.Column(db.Integer, nullable=False, default=1)
    size       = db.Column(db.String(20), nullable=False, default='M')  # quan trọng

# ============== Template Filters ==============
@app.template_filter('vnd')
def vnd(x):
    try:
        return f"{float(x):,.0f}₫"
    except Exception:
        return "0₫"

@app.template_filter('int0')
def int0(x):
    try:
        return int(x)
    except Exception:
        return 0

# ============== Seed & Migrate helpers ==============
def seed_products_if_empty():
    if Product.query.count() > 0:
        return
    data = [
        (1,"Adidas Predator New 2025",1290000,"shoe1.webp","Predator kiểm soát bóng tối ưu.", "38,39,40,41,42,43"),
        (2,"Nike Mercurial Vapor 15",1590000,"shoe2.webp","Vapor nhẹ, tăng tốc nhanh.", "38,39,40,41,42,43"),
        (3,"Puma Future Pro Max 007",1350000,"shoe3.webp","Linh hoạt, ôm chân.", "38,39,40,41,42"),
        (4,"Mizuno Neo Utral Max IV",1190000,"shoe4.webp","Chạm bóng mượt, cảm giác tự nhiên.", "39,40,41,42,43"),
        (5,"Adidas X Speedflow XXXX",1490000,"shoe5.webp","Tối đa tốc độ, đế siêu nhẹ.", "38,39,40,41,42,43"),
        (6,"Nike Tiempo Legend 101",1650000,"shoe6.webp","Da mềm, chuyền chính xác.", "39,40,41,42,43"),
        (7,"Adidas Copa Pure Vip III",1390000,"shoe7.webp","Cảm giác bóng cổ điển.", "38,39,40,41,42"),
        (8,"Nike Phantom GX Pro III",1690000,"shoe8.webp","Kiểm soát & dứt điểm chuẩn.", "39,40,41,42,43"),
        (9,"Puma Ultra Ultimate Vip",1420000,"shoe9.webp","Cực nhẹ, tăng tốc bùng nổ.", "38,39,40,41,42"),
        (10,"Mizuno Morelia Neo Beta",1750000,"shoe10.webp","Tối ưu kiểm soát & bền bỉ.", "39,40,41,42,43"),
    ]
    for pid, name, price, img, desc, sizes in data:
        db.session.add(Product(id=pid, name=name, price=price, image=img, stock=20,
                               description=desc, sizes=sizes))
    db.session.commit()
    print("✅ Seeded 10 products with description & sizes.")

def seed_user_demo_if_absent():
    if not User.query.filter_by(username="demo").first():
        db.session.add(User(username="demo", password="123456",
                            phone="0900000000", address="42 Nguyễn Hữu Tiến, TP.HCM"))
        db.session.commit()
        print("✅ Seeded demo user: demo / 123456")

def init_users_upgrade():
    cols = [r[1] for r in db.session.execute(db.text("PRAGMA table_info(users)")).fetchall()]
    altered = False
    if "phone" not in cols:
        db.session.execute(db.text("ALTER TABLE users ADD COLUMN phone VARCHAR(20)"))
        altered = True
    if "address" not in cols:
        db.session.execute(db.text("ALTER TABLE users ADD COLUMN address VARCHAR(255)"))
        altered = True
    if altered:
        db.session.commit()

def init_orders_upgrade():
    cols = [r[1] for r in db.session.execute(db.text("PRAGMA table_info(orders)")).fetchall()]
    altered = False
    if "status" not in cols:
        db.session.execute(db.text("ALTER TABLE orders ADD COLUMN status VARCHAR(50) DEFAULT 'pending'"))
        altered = True
    if "created_at" not in cols:
        db.session.execute(db.text("ALTER TABLE orders ADD COLUMN created_at TEXT"))
        db.session.execute(db.text("UPDATE orders SET created_at = datetime('now') WHERE created_at IS NULL"))
        altered = True
    if altered:
        db.session.commit()

def init_products_upgrade():
    cols = [r[1] for r in db.session.execute(db.text("PRAGMA table_info(products)")).fetchall()]
    altered = False
    if "description" not in cols:
        db.session.execute(db.text("ALTER TABLE products ADD COLUMN description TEXT"))
        altered = True
    if "sizes" not in cols:
        db.session.execute(db.text("ALTER TABLE products ADD COLUMN sizes VARCHAR(200)"))
        altered = True
    if altered:
        db.session.commit()
        print("✅ Upgraded products table (description, sizes).")

def init_carts_upgrade():
    """Không tạo unique 2 cột nữa; drop nếu tồn tại (di sản)."""
    db.create_all()
    try:
        db.session.execute(db.text("DROP INDEX IF EXISTS ux_cartitem_cart_product"))
        db.session.commit()
        print("✅ Dropped legacy index ux_cartitem_cart_product")
    except Exception:
        db.session.rollback()

def init_cartitems_upgrade():
    cols = [r[1] for r in db.session.execute(db.text("PRAGMA table_info(cart_items)")).fetchall()]
    altered = False
    if "size" not in cols:
        db.session.execute(db.text("ALTER TABLE cart_items ADD COLUMN size VARCHAR(20) DEFAULT 'M' NOT NULL"))
        altered = True
    idx_rows = db.session.execute(db.text("PRAGMA index_list(cart_items)")).fetchall()
    names = [r[1] for r in idx_rows] if idx_rows else []
    if "ux_cartitem_cart_product_size" not in names:
        db.session.execute(db.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_cartitem_cart_product_size ON cart_items (cart_id, product_id, size)"
        ))
        altered = True
    if altered:
        db.session.commit()
        print("✅ Upgraded cart_items table (size + unique 3 cột).")

def init_orderitems_upgrade():
    cols = [r[1] for r in db.session.execute(db.text("PRAGMA table_info(order_items)")).fetchall()]
    if "size" not in cols:
        db.session.execute(db.text("ALTER TABLE order_items ADD COLUMN size VARCHAR(20)"))
        db.session.commit()
        print("✅ Upgraded order_items table (size).")

def backfill_product_sizes_defaults():
    """Gán sizes mặc định nếu đang NULL/'' để dropdown luôn có dữ liệu."""
    default_sizes = "38,39,40,41,42,43"
    rows = db.session.execute(db.text("""
        SELECT id FROM products
        WHERE sizes IS NULL OR TRIM(sizes) = ''
    """)).fetchall()
    if rows:
        ids = tuple(r[0] for r in rows)
        db.session.execute(
            db.text(f"UPDATE products SET sizes = :sz WHERE id IN {ids}")
            , {"sz": default_sizes}
        )
        db.session.commit()
        print(f"✅ Backfilled sizes for {len(ids)} products.")

# ============== Helpers ==============
def _current_user():
    uname = session.get("user")
    return User.query.filter_by(username=uname).first() if uname else None

def _get_or_create_user_cart(user_id: int) -> Cart:
    cart = Cart.query.filter_by(user_id=user_id).first()
    if not cart:
        cart = Cart(user_id=user_id)
        db.session.add(cart); db.session.commit()
    return cart

def _cart_summary_session(cart_dict):
    """Session cart: key = 'pid|size'"""
    items, total = [], 0.0
    for key, qty in cart_dict.items():
        try:
            pid_str, size = key.split("|", 1)
            pid = int(pid_str); qty = int(qty)
        except Exception:
            continue
        if qty <= 0:
            continue
        p = Product.query.get(pid)
        if not p:
            continue
        subtotal = p.price * qty
        p._chosen_size = size
        items.append({"product": p, "qty": qty, "subtotal": subtotal, "size": size})
        total += subtotal
    return items, total

def _cart_summary_user(user_id):
    cart = _get_or_create_user_cart(user_id)
    ci_list = CartItem.query.filter_by(cart_id=cart.id).all()
    items, total = [], 0.0
    for ci in ci_list:
        if not ci.qty or ci.qty <= 0:
            continue
        p = Product.query.get(ci.product_id)
        if not p:
            continue
        subtotal = p.price * ci.qty
        p._chosen_size = ci.size
        items.append({"product": p, "qty": ci.qty, "subtotal": subtotal, "size": ci.size})
        total += subtotal
    return items, total

def _merge_session_cart_into_user(user_id):
    sess_cart = session.get("cart", {})
    if not sess_cart:
        return
    cart = _get_or_create_user_cart(user_id)
    for key, qty in sess_cart.items():
        try:
            pid_str, size = key.split("|", 1)
            pid = int(pid_str); qty = int(qty)
        except Exception:
            continue
        if qty <= 0:
            continue
        with db.session.no_autoflush:
            ci = CartItem.query.filter_by(cart_id=cart.id, product_id=pid, size=size).first()
        if ci:
            ci.qty += qty
        else:
            db.session.add(CartItem(cart_id=cart.id, product_id=pid, qty=qty, size=size))
    db.session.commit()
    session["cart"] = {}

# ============== Routes ==============
@app.route("/")
def index():
    products = Product.query.all()
    return render_template("index.html", products=products)

@app.route("/search")
def search():
    q = (request.args.get("q") or "").strip()
    if not q:
        return redirect(url_for("index"))
    products = Product.query.filter(
        or_(
            Product.name.ilike(f"%{q}%"),
            Product.description.ilike(f"%{q}%")
        )
    ).all()
    return render_template("index.html", products=products, q=q)

@app.route("/product/<int:pid>", methods=["GET"])
def product_detail(pid):
    p = Product.query.get_or_404(pid)
    size_list = [s.strip() for s in (p.sizes or "38,39,40,41,42,43").split(",") if s.strip()]
    return render_template("product_detail.html", p=p, size_list=size_list)

@app.route("/cart/count")
def cart_count():
    user = _current_user()
    if user:
        items, _ = _cart_summary_user(user.id)
    else:
        items, _ = _cart_summary_session(session.get("cart", {}))
    count = sum(i["qty"] for i in items)
    return jsonify({"count": int(count)})

# ----- Auth -----
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["username"].strip()
        p = request.form["password"].strip()
        user = User.query.filter_by(username=u, password=p).first()
        if user:
            session["user"] = user.username
            _merge_session_cart_into_user(user.id)
            return redirect(url_for("index"))
        return render_template("login.html", error="Sai tài khoản hoặc mật khẩu")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        u = request.form.get("username","").strip()
        p = request.form.get("password","").strip()
        phone = request.form.get("phone","").strip()
        addr  = request.form.get("address","").strip()
        if not u or not p or not phone or not addr:
            return render_template("register.html", error="Nhập đầy đủ thông tin!")
        if User.query.filter_by(username=u).first():
            return render_template("register.html", error="Username đã tồn tại")
        db.session.add(User(username=u, password=p, phone=phone, address=addr))
        db.session.commit()
        return redirect(url_for("login"))
    return render_template("register.html")

# ----- Giỏ hàng: thêm, cập nhật số lượng, xóa, đổi size -----
@app.route("/add_to_cart/<int:pid>", methods=["POST"])
def add_to_cart(pid):
    p = Product.query.get(pid)
    if not p:
        return jsonify({"ok": False, "message": "Không tìm thấy sản phẩm"}), 404

    size = request.form.get("size")
    if size is None and request.is_json:
        size = (request.json or {}).get("size")
    size = (size or "M").strip()

    try:
        qty = int(request.form.get("qty") or ((request.json or {}).get("qty") if request.is_json else 1) or 1)
    except Exception:
        qty = 1
    qty = max(1, qty)

    user = _current_user()
    if user:
        cart = _get_or_create_user_cart(user.id)
        with db.session.no_autoflush:
            ci = CartItem.query.filter_by(cart_id=cart.id, product_id=pid, size=size).first()
        if ci: ci.qty += qty
        else:  db.session.add(CartItem(cart_id=cart.id, product_id=pid, qty=qty, size=size))
        db.session.commit()
        items, _ = _cart_summary_user(user.id)
        count = sum(i["qty"] for i in items)
        return jsonify({"ok": True, "count": count})
    else:
        cart = session.get("cart", {})
        key = f"{pid}|{size}"
        cart[key] = cart.get(key, 0) + qty
        session["cart"] = cart
        count = sum(int(v or 0) for v in cart.values())
        return jsonify({"ok": True, "count": count})

@app.route("/cart")
def cart():
    user = _current_user()
    if user:
        items, total = _cart_summary_user(user.id)
    else:
        cart_dict = session.get("cart", {})
        items, total = _cart_summary_session(cart_dict)
    return render_template("cart.html", items=items, total=total)

@app.route("/cart/update", methods=["POST"])
def cart_update():
    pid = request.form.get("pid")
    qty = request.form.get("qty")
    size = (request.form.get("size") or "M").strip()
    try:
        pid = int(pid); qty = int(qty)
    except Exception:
        return jsonify({"ok": False, "message": "Dữ liệu không hợp lệ"}), 400

    user = _current_user()
    if user:
        cart = _get_or_create_user_cart(user.id)
        with db.session.no_autoflush:
            ci = CartItem.query.filter_by(cart_id=cart.id, product_id=pid, size=size).first()
        if qty <= 0:
            if ci: db.session.delete(ci); db.session.commit()
        else:
            if ci: ci.qty = qty
            else: db.session.add(CartItem(cart_id=cart.id, product_id=pid, size=size, qty=qty))
            db.session.commit()
        items, total = _cart_summary_user(user.id)
        price = next((i["product"].price for i in items if i["product"].id == pid and i["size"] == size), 0)
        item_sub = max(0, qty) * (price or 0)
        return jsonify({"ok": True, "pid": pid, "size": size, "qty": max(0, qty), "itemSubtotal": item_sub, "total": total})
    else:
        cart = session.get("cart", {})
        key = f"{pid}|{size}"
        if qty <= 0: cart.pop(key, None)
        else: cart[key] = qty
        session["cart"] = cart
        items, total = _cart_summary_session(cart)
        price = next((i["product"].price for i in items if i["product"].id == pid and i["size"] == size), 0)
        item_sub = max(0, qty) * (price or 0)
        return jsonify({"ok": True, "pid": pid, "size": size, "qty": max(0, qty), "itemSubtotal": item_sub, "total": total})

@app.route("/cart/remove", methods=["POST"])
def cart_remove():
    pid = request.form.get("pid")
    size = (request.form.get("size") or "M").strip()
    try:
        pid = int(pid)
    except Exception:
        return jsonify({"ok": False}), 400

    user = _current_user()
    if user:
        cart = _get_or_create_user_cart(user.id)
        with db.session.no_autoflush:
            ci = CartItem.query.filter_by(cart_id=cart.id, product_id=pid, size=size).first()
        if ci:
            db.session.delete(ci)
            db.session.commit()
        _, total = _cart_summary_user(user.id)
        return jsonify({"ok": True, "total": total})
    else:
        cart = session.get("cart", {})
        cart.pop(f"{pid}|{size}", None)
        session["cart"] = cart
        _, total = _cart_summary_session(cart)
        return jsonify({"ok": True, "total": total})

@app.route("/cart/clear", methods=["POST"])
def cart_clear():
    user = _current_user()
    if user:
        cart = _get_or_create_user_cart(user.id)
        db.session.execute(db.text("DELETE FROM cart_items WHERE cart_id = :cid"), {"cid": cart.id})
        db.session.commit()
        return jsonify({"ok": True, "total": 0})
    else:
        session["cart"] = {}
        return jsonify({"ok": True, "total": 0})

@app.route("/cart/change_size", methods=["POST"])
def cart_change_size():
    pid = request.form.get("pid")
    old_size = (request.form.get("old_size") or "").strip()
    new_size = (request.form.get("new_size") or "").strip()
    try:
        pid = int(pid)
    except Exception:
        return jsonify({"ok": False, "message": "Dữ liệu không hợp lệ"}), 400
    if not old_size or not new_size:
        return jsonify({"ok": False, "message": "Thiếu size"}), 400

    user = _current_user()
    if user:
        cart = _get_or_create_user_cart(user.id)
        with db.session.no_autoflush:
            cur = CartItem.query.filter_by(cart_id=cart.id, product_id=pid, size=old_size).first()
        if not cur:
            return jsonify({"ok": False, "message": "Không tìm thấy dòng giỏ cũ"}), 404
        with db.session.no_autoflush:
            dst = CartItem.query.filter_by(cart_id=cart.id, product_id=pid, size=new_size).first()
        if dst:
            dst.qty += cur.qty
            db.session.delete(cur)
        else:
            cur.size = new_size
        db.session.commit()
        _, total = _cart_summary_user(user.id)
        p = Product.query.get(pid)
        price = p.price if p else 0
        return jsonify({"ok": True, "pid": pid, "old_size": old_size, "new_size": new_size, "price": price, "total": total})
    else:
        cart = session.get("cart", {})
        old_key = f"{pid}|{old_size}"
        qty = cart.get(old_key)
        if qty is None:
            return jsonify({"ok": False, "message": "Không tìm thấy dòng giỏ cũ"}), 404
        new_key = f"{pid}|{new_size}"
        cart[new_key] = cart.get(new_key, 0) + qty
        cart.pop(old_key, None)
        session["cart"] = cart
        items, total = _cart_summary_session(cart)
        p = Product.query.get(pid)
        price = p.price if p else 0
        return jsonify({"ok": True, "pid": pid, "old_size": old_size, "new_size": new_size, "price": price, "total": total})

# ----- Thanh toán -----
@app.route("/checkout", methods=["GET","POST"])
def checkout():
    user = _current_user()
    if not user:
        return redirect(url_for("login"))
    if request.method == "GET":
        return redirect(url_for("cart"))

    items, total = _cart_summary_user(user.id)
    if not items:
        return redirect(url_for("cart"))

    order = Order(user_id=user.id, total=total, status="pending")
    db.session.add(order); db.session.commit()

    for it in items:
        p = it["product"]; q = it["qty"]; size = it.get("size")
        db.session.add(OrderItem(order_id=order.id, product_id=p.id, qty=q, price_each=p.price, size=size))
    db.session.commit()

    # Clear giỏ
    cart = _get_or_create_user_cart(user.id)
    db.session.execute(db.text("DELETE FROM cart_items WHERE cart_id = :cid"), {"cid": cart.id})
    db.session.commit()

    created_str = to_vn_timestr(order.created_at or datetime.utcnow())
    item_rows = [{"name": it["product"].name, "price": it["product"].price, "qty": it["qty"],
                  "subtotal": it["subtotal"], "size": it.get("size")} for it in items]
    return render_template("order_success.html",
                           order=order, user=user, items=item_rows, total=total, created_at_str=created_str)

# ----- Profile -----
def login_required(f):
    @wraps(f)
    def _wrap(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return _wrap

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = _current_user()
    message = None
    error = None

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            phone = (request.form.get("phone") or "").strip()
            address = (request.form.get("address") or "").strip()
            if not phone or not address:
                error = "Vui lòng nhập đầy đủ SĐT và Địa chỉ."
            else:
                user.phone = phone
                user.address = address
                db.session.commit()
                message = "Đã cập nhật hồ sơ thành công."

        elif action == "change_password":
            current_pw = (request.form.get("current_password") or "").strip()
            new_pw     = (request.form.get("new_password") or "").strip()
            confirm_pw = (request.form.get("confirm_password") or "").strip()

            if current_pw != user.password:
                error = "Mật khẩu hiện tại không đúng."
            elif len(new_pw) < 6:
                error = "Mật khẩu mới phải từ 6 ký tự."
            elif new_pw != confirm_pw:
                error = "Xác nhận mật khẩu không khớp."
            else:
                user.password = new_pw
                db.session.commit()
                message = "Đã đổi mật khẩu thành công."

    return render_template("profile.html", user=user, message=message, error=error)

# =================== Main ===================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        init_users_upgrade()
        init_orders_upgrade()
        init_products_upgrade()
        init_carts_upgrade()        # 🔻 drop legacy unique (2 cột)
        init_cartitems_upgrade()    # 🔺 ensure unique (3 cột: cart_id, product_id, size)
        init_orderitems_upgrade()
        seed_products_if_empty()
        backfill_product_sizes_defaults()
        seed_user_demo_if_absent()
    app.run(host="0.0.0.0", port=5000, debug=True)

