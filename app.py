"""
app.py - Main Flask Application
================================

PAGE-TO-PAGE ROUTING MAP (use this while debugging)
----------------------------------------------------

CUSTOMER PAGES (catalog)
  GET  /                          -> home.html          (all men's products)
  GET  /category/<category>       -> category.html      (e.g. /category/Shirt)
  GET  /category/<cat>/<sub>      -> subcategory.html   (e.g. /category/Shirt/Linen)

AUTH PAGES (Supabase login)
  GET  /login                     -> login.html
  POST /login                     -> validates user -> redirects to / or /book-slot
  GET  /register                  -> register.html
  POST /register                  -> creates account -> redirects to /login
  GET  /logout                    -> clears session   -> redirects to /

BOOKING PAGES (login required)
  GET  /book-slot                 -> book_slot.html     (pick date, time, address, phone)
  POST /book-slot                 -> saves booking    -> redirects to /my-bookings
  GET  /my-bookings               -> my_bookings.html (user's own bookings)

ADMIN PAGES (password required — set ADMIN_PASSWORD in .env)
  GET  /admin/login               -> admin_login.html   (staff enters admin password)
  POST /admin/login               -> checks password  -> redirects to /admin
  GET  /admin/logout              -> clears admin session -> redirects home
  GET  /admin                     -> admin_upload.html  (upload stock; login required)
  POST /admin/upload              -> saves image+data   -> redirects back to /admin
  GET  /admin/bookings            -> admin_bookings.html (all bookings; login required)

Run locally:  python app.py
Then open:     http://127.0.0.1:5000/
"""

import os
import uuid
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from config import Config
from supabase_client import get_supabase, restore_user_session

# ---------------------------------------------------------------------------
# Flask app setup
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.config.from_object(Config)

# Men's clothing categories shown as filter buttons on the home page
MEN_CATEGORIES = ["Shirt", "Pant", "Kurta"]

# Example sub-categories per category (admin can type custom ones too)
SUB_CATEGORIES = {
    "Shirt": ["Linen Shirt", "Cotton Shirt", "Formal Shirt", "Casual Shirt"],
    "Pant": ["Formal Pant", "Casual Pant", "Linen Pant", "Chinos"],
    "Kurta": ["Cotton Kurta", "Silk Kurta", "Festive Kurta", "Casual Kurta"],
}

# Home measurement time slots offered to customers
TIME_SLOTS = [
    "09:00 AM",
    "10:00 AM",
    "11:00 AM",
    "12:00 PM",
    "02:00 PM",
    "03:00 PM",
    "04:00 PM",
    "05:00 PM",
    "06:00 PM",
]


# ---------------------------------------------------------------------------
# Global template variables (available in every HTML page)
# ---------------------------------------------------------------------------
@app.context_processor
def inject_globals():
    """Injects men's categories into base.html navbar on all pages."""
    return {"categories": MEN_CATEGORIES}


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def allowed_file(filename: str) -> bool:
    """Return True if uploaded file has an allowed image extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def login_required(view_func):
    """
    Decorator: blocks a route unless the user is logged in.
    Used by /book-slot and /my-bookings.
    If not logged in -> flash message -> redirect to /login.
    """

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to book a home measurement slot.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


def admin_required(view_func):
    """
    Decorator: blocks admin routes unless staff entered the admin password.
    Used by /admin, /admin/upload, and /admin/bookings.
    If not logged in as admin -> redirect to /admin/login.
    """

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Admin access only. Please log in with the admin password.", "warning")
            return redirect(url_for("admin_login", next=request.endpoint))
        return view_func(*args, **kwargs)

    return wrapped


def get_products(category: str | None = None, sub_category: str | None = None) -> list:
    """
    Fetch products from Supabase.
    Optional filters: category (Shirt/Pant/Kurta) and sub_category.
    """
    supabase = get_supabase()
    query = supabase.table("products").select("*").order("created_at", desc=True)

    if category:
        query = query.eq("category", category)
    if sub_category:
        query = query.eq("sub_category", sub_category)

    response = query.execute()
    return response.data or []


def get_booked_slots(slot_date: str) -> set:
    """Return set of time strings already booked on a given date (YYYY-MM-DD)."""
    supabase = get_supabase()
    response = (
        supabase.table("bookings")
        .select("slot_time")
        .eq("slot_date", slot_date)
        .execute()
    )
    return {row["slot_time"] for row in (response.data or [])}


def get_available_dates(days_ahead: int = 14) -> list:
    """Next N calendar dates customers can book (starting tomorrow)."""
    today = date.today()
    return [today + timedelta(days=offset) for offset in range(1, days_ahead + 1)]


# ---------------------------------------------------------------------------
# ROUTE: Home page - shows ALL men's products
# URL: GET /
# Template: home.html
# Links from here: category buttons -> /category/<name>
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    """Home page: full product grid + category filter buttons."""
    try:
        products = get_products()
    except RuntimeError as exc:
        flash(str(exc), "danger")
        products = []

    return render_template(
        "home.html",
        products=products,
        categories=MEN_CATEGORIES,
        page_title="Men's Tailoring - Home",
    )


# ---------------------------------------------------------------------------
# ROUTE: Category filter page
# URL: GET /category/<category>
# Example: /category/Shirt  -> only shirts
# Template: category.html
# Links: sub-category chips -> /category/<cat>/<sub>
# ---------------------------------------------------------------------------
@app.route("/category/<category>")
def category_page(category: str):
    """Show products for one category (Shirt, Pant, or Kurta)."""
    if category not in MEN_CATEGORIES:
        flash("Category not found. Showing men's home page instead.", "warning")
        return redirect(url_for("home"))

    try:
        products = get_products(category=category)
    except RuntimeError as exc:
        flash(str(exc), "danger")
        products = []

    sub_cats = SUB_CATEGORIES.get(category, [])

    return render_template(
        "category.html",
        products=products,
        category=category,
        sub_categories=sub_cats,
        categories=MEN_CATEGORIES,
        page_title=f"Men's {category}s",
    )


# ---------------------------------------------------------------------------
# ROUTE: Sub-category filter page
# URL: GET /category/<category>/<sub_category>
# Example: /category/Shirt/Linen Shirt
# Template: subcategory.html
# ---------------------------------------------------------------------------
@app.route("/category/<category>/<path:sub_category>")
def subcategory_page(category: str, sub_category: str):
    """Show products for one category + one sub-category."""
    if category not in MEN_CATEGORIES:
        flash("Category not found.", "warning")
        return redirect(url_for("home"))

    try:
        products = get_products(category=category, sub_category=sub_category)
    except RuntimeError as exc:
        flash(str(exc), "danger")
        products = []

    return render_template(
        "subcategory.html",
        products=products,
        category=category,
        sub_category=sub_category,
        categories=MEN_CATEGORIES,
        page_title=f"Men's {sub_category}",
    )


# ---------------------------------------------------------------------------
# ROUTE: Login page
# GET  /login  -> show login form (login.html)
# POST /login  -> check email/password with Supabase Auth
#                 success -> session saved -> redirect home or book-slot
#                 failure -> stay on login.html with error flash
# ---------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    """User login via Supabase Auth."""
    if request.method == "GET":
        return render_template("login.html", page_title="Login")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    if not email or not password:
        flash("Email and password are required.", "danger")
        return render_template("login.html", page_title="Login")

    try:
        supabase = get_supabase()
        result = supabase.auth.sign_in_with_password({"email": email, "password": password})

        user = result.user
        auth_session = result.session

        if not user or not auth_session:
            flash("Login failed. Check your email and password.", "danger")
            return render_template("login.html", page_title="Login")

        # Store login state in Flask session cookie (browser)
        session["user_id"] = user.id
        session["user_email"] = user.email
        session["access_token"] = auth_session.access_token
        session["refresh_token"] = auth_session.refresh_token

        # Customer login must never show admin navbar (clear old admin session)
        session.pop("admin_logged_in", None)

        flash("Logged in successfully.", "success")

        # If user came from "Login to Book Slot", send them to booking page
        next_page = request.form.get("next") or request.args.get("next")
        if next_page == "book":
            return redirect(url_for("book_slot"))

        return redirect(url_for("home"))

    except Exception as exc:
        error_text = str(exc).lower()
        if "email not confirmed" in error_text or "not confirmed" in error_text:
            flash(
                "Please confirm your email first. Check your inbox for the Supabase confirmation link, then log in again.",
                "warning",
            )
        elif "invalid login credentials" in error_text or "invalid" in error_text:
            flash(
                "Invalid email or password. If you just registered, confirm your email first (check inbox/spam).",
                "danger",
            )
        else:
            flash(f"Login failed: {exc}", "danger")
        return render_template("login.html", page_title="Login")


# ---------------------------------------------------------------------------
# ROUTE: Register page
# GET  /register -> show signup form (register.html)
# POST /register -> create Supabase Auth user -> redirect to /login
# ---------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    """New customer registration via Supabase Auth."""
    if request.method == "GET":
        return render_template("register.html", page_title="Register")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    phone = request.form.get("phone", "").strip()

    if not email or not password:
        flash("Email and password are required.", "danger")
        return render_template("register.html", page_title="Register")

    if len(password) < 6:
        flash("Password must be at least 6 characters.", "danger")
        return render_template("register.html", page_title="Register")

    try:
        supabase = get_supabase()
        # phone is stored in user metadata for convenience
        result = supabase.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {"data": {"phone": phone}},
            }
        )

        # New customer account — hide any previous admin navbar state
        session.pop("admin_logged_in", None)

        # If email confirmation is ON in Supabase, session is empty until user clicks email link
        if result.session:
            flash("Account created. You can log in now.", "success")
        else:
            flash(
                "Account created! Check your email and click the confirmation link before logging in.",
                "warning",
            )
        return redirect(url_for("login"))

    except Exception as exc:
        error_text = str(exc).lower()
        if "already registered" in error_text or "already exists" in error_text:
            flash("This email is already registered. Try logging in instead.", "warning")
            return redirect(url_for("login"))
        flash(f"Registration failed: {exc}", "danger")
        return render_template("register.html", page_title="Register")


# ---------------------------------------------------------------------------
# ROUTE: Logout
# GET /logout -> clear Flask session -> redirect to home
# ---------------------------------------------------------------------------
@app.route("/logout")
def logout():
    """Log out the customer account only (admin session is cleared too)."""
    session.pop("user_id", None)
    session.pop("user_email", None)
    session.pop("access_token", None)
    session.pop("refresh_token", None)
    session.pop("admin_logged_in", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


# ---------------------------------------------------------------------------
# ROUTE: Book home measurement slot
# GET  /book-slot -> book_slot.html (login required)
# POST /book-slot -> insert row in Supabase bookings table
#                    -> redirect to /my-bookings
# ---------------------------------------------------------------------------
@app.route("/book-slot", methods=["GET", "POST"])
@login_required
def book_slot():
    """Customer books a tailor visit for home measurement."""
    available_dates = get_available_dates()

    if request.method == "GET":
        # ?slot_date=YYYY-MM-DD lets user refresh available times without JavaScript
        date_param = request.args.get("slot_date", "").strip()
        if date_param:
            default_date = date_param
        else:
            default_date = available_dates[0].isoformat() if available_dates else ""

        booked = get_booked_slots(default_date) if default_date else set()

        return render_template(
            "book_slot.html",
            page_title="Book Home Measurement",
            available_dates=available_dates,
            time_slots=TIME_SLOTS,
            booked_slots=booked,
            default_date=default_date,
        )

    # POST: save booking
    slot_date = request.form.get("slot_date", "").strip()
    slot_time = request.form.get("slot_time", "").strip()
    address = request.form.get("address", "").strip()
    phone = request.form.get("phone", "").strip()

    if not all([slot_date, slot_time, address, phone]):
        flash("All fields are required to book a slot.", "danger")
        return redirect(url_for("book_slot"))

    if slot_time not in TIME_SLOTS:
        flash("Invalid time slot selected.", "danger")
        return redirect(url_for("book_slot"))

    if slot_time in get_booked_slots(slot_date):
        flash("That slot is already booked. Please pick another time.", "warning")
        return redirect(url_for("book_slot"))

    try:
        supabase = get_supabase()
        restore_user_session(
            supabase,
            session.get("access_token", ""),
            session.get("refresh_token", ""),
        )

        supabase.table("bookings").insert(
            {
                "user_id": session["user_id"],
                "user_email": session.get("user_email", ""),
                "address": address,
                "phone": phone,
                "slot_date": slot_date,
                "slot_time": slot_time,
                "status": "pending",
            }
        ).execute()

        flash("Home measurement slot booked successfully!", "success")
        return redirect(url_for("my_bookings"))

    except Exception as exc:
        error_text = str(exc).lower()
        if "duplicate" in error_text or "unique" in error_text:
            flash("That slot was just taken. Please choose another time.", "warning")
        else:
            flash(f"Booking failed: {exc}", "danger")
        return redirect(url_for("book_slot"))


# ---------------------------------------------------------------------------
# ROUTE: My bookings (logged-in user only)
# GET /my-bookings -> my_bookings.html
# ---------------------------------------------------------------------------
@app.route("/my-bookings")
@login_required
def my_bookings():
    """Show bookings belonging to the logged-in user."""
    bookings = []

    try:
        supabase = get_supabase()
        response = (
            supabase.table("bookings")
            .select("*")
            .eq("user_id", session["user_id"])
            .order("slot_date", desc=False)
            .execute()
        )
        bookings = response.data or []
    except RuntimeError as exc:
        flash(str(exc), "danger")
    except Exception as exc:
        flash(f"Could not load bookings: {exc}", "danger")

    return render_template(
        "my_bookings.html",
        bookings=bookings,
        page_title="My Bookings",
    )


# ---------------------------------------------------------------------------
# ROUTE: Admin login (separate from customer Supabase login)
# GET  /admin/login -> admin_login.html
# POST /admin/login -> checks ADMIN_PASSWORD from .env -> sets admin session
# ---------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Staff login for upload panel and bookings dashboard."""
    if session.get("admin_logged_in"):
        return redirect(url_for("admin_panel"))

    if not Config.ADMIN_PASSWORD:
        flash("Admin password is not set. Add ADMIN_PASSWORD to your .env file.", "danger")
        return render_template("admin_login.html", page_title="Admin Login")

    if request.method == "GET":
        return render_template("admin_login.html", page_title="Admin Login")

    password = request.form.get("password", "")

    if password == Config.ADMIN_PASSWORD:
        session["admin_logged_in"] = True
        flash("Admin login successful.", "success")

        # Send admin back to the page they tried to open (e.g. admin_bookings)
        next_page = request.form.get("next", "").strip()
        if next_page == "admin_bookings":
            return redirect(url_for("admin_bookings"))
        if next_page == "admin_panel":
            return redirect(url_for("admin_panel"))
        return redirect(url_for("admin_panel"))

    flash("Wrong admin password. Try again.", "danger")
    return render_template("admin_login.html", page_title="Admin Login")


# ---------------------------------------------------------------------------
# ROUTE: Admin logout (does NOT log out the customer account)
# GET /admin/logout -> clears admin_logged_in -> redirect home
# ---------------------------------------------------------------------------
@app.route("/admin/logout")
def admin_logout():
    """Log out from admin panel only. Customer login stays active."""
    session.pop("admin_logged_in", None)
    flash("Admin logged out.", "info")
    return redirect(url_for("home"))


# ---------------------------------------------------------------------------
# ROUTE: Admin upload panel (password required)
# GET  /admin -> admin_upload.html (form to upload men's clothing)
# POST /admin/upload -> save image to static/uploads + insert product in DB
#                       -> redirect back to /admin
# ---------------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_panel():
    """Admin page to upload new men's clothing stock."""
    try:
        products = get_products()
    except RuntimeError as exc:
        flash(str(exc), "danger")
        products = []

    return render_template(
        "admin_upload.html",
        products=products,
        categories=MEN_CATEGORIES,
        sub_categories=SUB_CATEGORIES,
        page_title="Admin Upload",
    )


@app.route("/admin/upload", methods=["POST"])
@admin_required
def admin_upload():
    """
  Handles the admin form POST from admin_upload.html.
  Saves image file locally, stores product row in Supabase.
  """
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    sub_category = request.form.get("sub_category", "").strip()
    price_raw = request.form.get("price", "").strip()
    image_file = request.files.get("image")

    if not all([name, category, sub_category, image_file]) or not image_file.filename:
        flash("Name, category, sub-category, and image are required.", "danger")
        return redirect(url_for("admin_panel"))

    if category not in MEN_CATEGORIES:
        flash("Invalid category. Use Shirt, Pant, or Kurta.", "danger")
        return redirect(url_for("admin_panel"))

    if not allowed_file(image_file.filename):
        flash("Invalid image type. Use png, jpg, jpeg, webp, or gif.", "danger")
        return redirect(url_for("admin_panel"))

    # Unique filename so two uploads never overwrite each other
    original = secure_filename(image_file.filename)
    unique_name = f"{uuid.uuid4().hex}_{original}"
    upload_dir = os.path.join(app.root_path, Config.UPLOAD_FOLDER)
    os.makedirs(upload_dir, exist_ok=True)
    save_path = os.path.join(upload_dir, unique_name)
    image_file.save(save_path)

    # Path stored in DB for templates: url_for('static', filename=image_path)
    image_path = f"uploads/{unique_name}"

    price = float(price_raw) if price_raw else None

    try:
        supabase = get_supabase()
        supabase.table("products").insert(
            {
                "name": name,
                "category": category,
                "sub_category": sub_category,
                "image_path": image_path,
                "price": price,
            }
        ).execute()
        flash("Product uploaded successfully.", "success")

    except Exception as exc:
        flash(f"Upload failed: {exc}", "danger")

    return redirect(url_for("admin_panel"))


# ---------------------------------------------------------------------------
# ROUTE: Admin view all bookings
# GET /admin/bookings -> admin_bookings.html
# ---------------------------------------------------------------------------
@app.route("/admin/bookings")
@admin_required
def admin_bookings():
    """Admin sees every home measurement booking."""
    bookings = []

    try:
        supabase = get_supabase()
        response = (
            supabase.table("bookings")
            .select("*")
            .order("slot_date", desc=False)
            .order("slot_time", desc=False)
            .execute()
        )
        bookings = response.data or []
    except RuntimeError as exc:
        flash(str(exc), "danger")
    except Exception as exc:
        flash(f"Could not load bookings: {exc}", "danger")

    return render_template(
        "admin_bookings.html",
        bookings=bookings,
        page_title="All Bookings (Admin)",
    )


# ---------------------------------------------------------------------------
# Start the development server
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # debug=True auto-reloads when you edit files (development only)
    app.run(debug=True, host="127.0.0.1", port=5000)
