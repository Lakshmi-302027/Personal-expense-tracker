import os
from collections import defaultdict
from datetime import date, datetime
from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from models import db, User, Transaction

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")

# Support both local SQLite and hosted PostgreSQL (Render/Railway)
database_url = os.getenv("DATABASE_URL", "sqlite:///expenses.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message_category = "info"
login_manager.init_app(app)

CATEGORIES = [
    "Food & Dining",
    "Transport & Travel",
    "Bills & Utilities",
    "Shopping",
    "Entertainment",
    "Health & Fitness",
    "Education",
    "Salary / Freelance",
    "Other",
]


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


with app.app_context():
    db.create_all()


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


# ---------------- AUTHENTICATION ROUTES ---------------- #

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash("Username or email already exists.", "warning")
            return redirect(url_for("register"))

        new_user = User(username=username, email=email)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash(f"Welcome back, {user.username}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------------- DASHBOARD & ANALYTICS ---------------- #

@app.route("/dashboard")
@login_required
def dashboard():
    # Read filter parameters
    selected_category = request.args.get("category", "")
    selected_type = request.args.get("type", "")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")

    query = Transaction.query.filter_by(user_id=current_user.id)

    if selected_category:
        query = query.filter_by(category=selected_category)
    if selected_type in ("expense", "income"):
        query = query.filter_by(type=selected_type)
    if start_date:
        try:
            query = query.filter(Transaction.date >= datetime.strptime(start_date, "%Y-%m-%d").date())
        except ValueError:
            pass
    if end_date:
        try:
            query = query.filter(Transaction.date <= datetime.strptime(end_date, "%Y-%m-%d").date())
        except ValueError:
            pass

    transactions = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()

    # Summary totals (based on active filters)
    total_income = sum(t.amount for t in transactions if t.type == "income")
    total_expense = sum(t.amount for t in transactions if t.type == "expense")
    net_balance = total_income - total_expense

    # Current month's spending vs monthly budget
    today = date.today()
    month_start = today.replace(day=1)
    current_month_expenses = (
        db.session.query(db.func.coalesce(db.func.sum(Transaction.amount), 0.0))
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.type == "expense",
            Transaction.date >= month_start,
        )
        .scalar()
    )

    budget = current_user.monthly_budget or 0.0
    budget_percent = min(round((current_month_expenses / budget) * 100, 1), 100) if budget > 0 else 0
    over_budget = budget > 0 and current_month_expenses > budget

    # Chart 1: Category-wise expense breakdown
    category_totals = defaultdict(float)
    for t in transactions:
        if t.type == "expense":
            category_totals[t.category] += t.amount

    category_labels = list(category_totals.keys())
    category_values = [round(v, 2) for v in category_totals.values()]

    # Chart 2: Monthly income vs expense trend (chronological)
    all_user_txns = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.asc()).all()
    monthly_expense = defaultdict(float)
    monthly_income = defaultdict(float)

    for t in all_user_txns:
        month_key = t.date.strftime("%Y-%m")
        if t.type == "expense":
            monthly_expense[month_key] += t.amount
        else:
            monthly_income[month_key] += t.amount

    all_months = sorted(set(list(monthly_expense.keys()) + list(monthly_income.keys())))[-6:]
    month_labels = [datetime.strptime(m, "%Y-%m").strftime("%b %Y") for m in all_months]
    month_expense_values = [round(monthly_expense[m], 2) for m in all_months]
    month_income_values = [round(monthly_income[m], 2) for m in all_months]

    return render_template(
        "dashboard.html",
        transactions=transactions,
        categories=CATEGORIES,
        selected_category=selected_category,
        selected_type=selected_type,
        start_date=start_date,
        end_date=end_date,
        total_income=total_income,
        total_expense=total_expense,
        net_balance=net_balance,
        current_month_expenses=current_month_expenses,
        budget=budget,
        budget_percent=budget_percent,
        over_budget=over_budget,
        category_labels=category_labels,
        category_values=category_values,
        month_labels=month_labels,
        month_expense_values=month_expense_values,
        month_income_values=month_income_values,
        today=today.isoformat(),
    )


# ---------------- EXPENSE CRUD & BUDGET ---------------- #

@app.route("/add", methods=["POST"])
@login_required
def add_transaction():
    title = request.form.get("title", "").strip()
    amount_raw = request.form.get("amount", "")
    txn_type = request.form.get("type", "expense")
    category = request.form.get("category", "Other")
    date_raw = request.form.get("date", "")
    notes = request.form.get("notes", "").strip()

    try:
        amount = float(amount_raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        flash("Please enter a valid positive amount.", "danger")
        return redirect(url_for("dashboard"))

    try:
        txn_date = datetime.strptime(date_raw, "%Y-%m-%d").date() if date_raw else date.today()
    except ValueError:
        txn_date = date.today()

    if not title or txn_type not in ("expense", "income"):
        flash("Please fill in all required fields.", "danger")
        return redirect(url_for("dashboard"))

    txn = Transaction(
        user_id=current_user.id,
        title=title,
        amount=amount,
        type=txn_type,
        category=category,
        date=txn_date,
        notes=notes,
    )
    db.session.add(txn)
    db.session.commit()
    flash("Transaction added!", "success")
    return redirect(url_for("dashboard"))


@app.route("/edit/<int:txn_id>", methods=["GET", "POST"])
@login_required
def edit_transaction(txn_id):
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()

    if request.method == "POST":
        txn.title = request.form.get("title", txn.title).strip()
        try:
            amount = float(request.form.get("amount", txn.amount))
            if amount <= 0:
                raise ValueError
            txn.amount = amount
        except ValueError:
            flash("Amount must be a positive number.", "danger")
            return redirect(url_for("edit_transaction", txn_id=txn.id))

        txn_type = request.form.get("type", txn.type)
        if txn_type in ("expense", "income"):
            txn.type = txn_type

        txn.category = request.form.get("category", txn.category)
        date_raw = request.form.get("date", "")
        if date_raw:
            try:
                txn.date = datetime.strptime(date_raw, "%Y-%m-%d").date()
            except ValueError:
                pass
        txn.notes = request.form.get("notes", "").strip()

        db.session.commit()
        flash("Transaction updated!", "success")
        return redirect(url_for("dashboard"))

    return render_template("edit_expense.html", txn=txn, categories=CATEGORIES)


@app.route("/delete/<int:txn_id>", methods=["POST"])
@login_required
def delete_transaction(txn_id):
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    db.session.delete(txn)
    db.session.commit()
    flash("Transaction deleted.", "info")
    return redirect(url_for("dashboard"))


@app.route("/budget", methods=["POST"])
@login_required
def update_budget():
    try:
        new_budget = float(request.form.get("monthly_budget", 0))
        if new_budget < 0:
            raise ValueError
        current_user.monthly_budget = new_budget
        db.session.commit()
        flash("Monthly budget updated!", "success")
    except ValueError:
        flash("Please enter a valid budget amount.", "danger")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)
