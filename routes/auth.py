from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models import Company, User, PricingSettings

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        company_name = (request.form.get("company_name") or "").strip()
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""

        errors = []
        if not company_name:
            errors.append("اسم الشركة مطلوب.")
        if not full_name:
            errors.append("الاسم الكامل مطلوب.")
        if not email or "@" not in email:
            errors.append("البريد الإلكتروني غير صالح.")
        if len(password) < 6:
            errors.append("كلمة المرور يجب أن تكون 6 أحرف على الأقل.")
        if password != confirm:
            errors.append("كلمتا المرور غير متطابقتين.")
        if User.query.filter_by(email=email).first():
            errors.append("هذا البريد الإلكتروني مسجل بالفعل.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template(
                "auth/register.html",
                company_name=company_name,
                full_name=full_name,
                email=email,
            )

        company = Company(name=company_name)
        db.session.add(company)
        db.session.flush()

        user = User(
            company_id=company.id,
            email=email,
            full_name=full_name,
            role="owner",
        )
        user.set_password(password)
        db.session.add(user)

        settings = PricingSettings(company_id=company.id)
        db.session.add(settings)
        db.session.commit()

        login_user(user)
        flash(f"أهلاً بك في منصتي، {full_name}!", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            next_url = request.args.get("next") or url_for("main.dashboard")
            return redirect(next_url)
        flash("البريد الإلكتروني أو كلمة المرور غير صحيحة.", "error")
        return render_template("auth/login.html", email=email)

    return render_template("auth/login.html")


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("تم تسجيل الخروج.", "success")
    return redirect(url_for("main.landing"))
