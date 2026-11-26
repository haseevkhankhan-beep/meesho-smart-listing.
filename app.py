import os, uuid, base64, json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from openai import OpenAI
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(ROOT, "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "CHANGE-THIS-BEFORE-DEPLOYMENT")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(ROOT, "studio.db"))
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024
db = SQLAlchemy(app)
login = LoginManager(app)
login.login_view = "login"
ALLOWED = {"jpg", "jpeg", "png", "webp"}

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

class Listing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    image_name = db.Column(db.String(255), nullable=False)
    title = db.Column(db.String(300), default="")
    description = db.Column(db.Text, default="")
    category = db.Column(db.String(150), default="")
    attributes = db.Column(db.Text, default="{}")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

with app.app_context():
    db.create_all()

def image_data_url(path):
    ext = path.rsplit(".", 1)[-1].lower()
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/png" if ext == "png" else "image/webp")
    with open(path, "rb") as f:
        raw = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{raw}"

@app.route("/")
def home():
    if current_user.is_authenticated:
        items = Listing.query.filter_by(user_id=current_user.id).order_by(Listing.created_at.desc()).all()
        return render_template("dashboard.html", items=items)
    return render_template("login.html", mode="welcome")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not email or len(password) < 10:
            flash("ईमेल भरें और कम से कम 10 अक्षर का पासवर्ड रखें।")
        elif User.query.filter_by(email=email).first():
            flash("इस ईमेल से अकाउंट पहले से मौजूद है।")
        else:
            user = User(email=email, password_hash=generate_password_hash(password))
            db.session.add(user); db.session.commit()
            login_user(user)
            return redirect(url_for("home"))
    return render_template("login.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login_route():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            login_user(user)
            return redirect(url_for("home"))
        flash("ईमेल या पासवर्ड सही नहीं है।")
    return render_template("login.html", mode="login")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/api/analyze", methods=["POST"])
@login_required
def analyze():
    f = request.files.get("photo")
    if not f or not f.filename or "." not in f.filename:
        return jsonify(error="कृपया प्रोडक्ट फोटो चुनें।"), 400
    ext = f.filename.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED:
        return jsonify(error="JPG, PNG या WEBP फोटो अपलोड करें।"), 400
    try:
        im = Image.open(f.stream)
        im.verify()
        f.stream.seek(0)
    except Exception:
        return jsonify(error="यह वैध इमेज फाइल नहीं है।"), 400

    safe_name = uuid.uuid4().hex + "." + ext
    path = os.path.join(UPLOAD_DIR, safe_name)
    f.save(path)

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return jsonify(error="AI चालू करने के लिए सर्वर पर OPENAI_API_KEY सेट करना होगा। फोटो सर्वर पर सेव हो गई है।", image=safe_name), 503

    try:
        client = OpenAI(api_key=api_key)
        model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
        prompt = """Look at this product photo and return ONLY valid JSON with keys:
product_name, category, visible_colour, visible_material_guess, pattern_or_style,
target_audience_guess, title, description, keywords, uncertain_fields.
Do not invent exact fabric, brand, size, quantity, certification, or performance claims.
Mark uncertain details as unknown or guesses. Write listing title/description in simple English suitable for an Indian marketplace.
"""
        response = client.responses.create(
            model=model,
            input=[{"role":"user","content":[
                {"type":"input_text","text":prompt},
                {"type":"input_image","image_url":image_data_url(path)}
            ]}]
        )
        raw = response.output_text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]
        data = json.loads(raw)
        item = Listing(
            user_id=current_user.id, image_name=safe_name,
            title=str(data.get("title", ""))[:300],
            description=str(data.get("description", "")),
            category=str(data.get("category", ""))[:150],
            attributes=json.dumps(data, ensure_ascii=False)
        )
        db.session.add(item); db.session.commit()
        return jsonify(id=item.id, image=url_for("uploaded", filename=safe_name), listing=data)
    except Exception as e:
        return jsonify(error="AI विश्लेषण पूरा नहीं हुआ। API key, बिलिंग और मॉडल सेटिंग जांचें।", detail=str(e), image=safe_name), 502

@app.route("/uploads/<filename>")
@login_required
def uploaded(filename):
    item = Listing.query.filter_by(user_id=current_user.id, image_name=filename).first()
    # Uploaded image is served only when it belongs to the logged-in user's saved listing.
    if not item:
        return "Not found", 404
    return send_from_directory(UPLOAD_DIR, filename)

@app.route("/api/listings")
@login_required
def listings():
    items = Listing.query.filter_by(user_id=current_user.id).order_by(Listing.created_at.desc()).all()
    return jsonify([{"id":x.id,"title":x.title,"description":x.description,"category":x.category,
                     "image":url_for("uploaded", filename=x.image_name)} for x in items])

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
