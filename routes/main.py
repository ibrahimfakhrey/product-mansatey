from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user
from models import Material, Product

bp = Blueprint("main", __name__)


@bp.route("/")
def landing():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("landing.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    cid = current_user.company_id
    materials_count = Material.query.filter_by(company_id=cid, is_active=True).count()
    products_count = Product.query.filter_by(company_id=cid, is_active=True).count()
    recent_products = (
        Product.query.filter_by(company_id=cid, is_active=True)
        .order_by(Product.updated_at.desc())
        .limit(5)
        .all()
    )
    recent_materials = (
        Material.query.filter_by(company_id=cid, is_active=True)
        .order_by(Material.updated_at.desc())
        .limit(5)
        .all()
    )
    return render_template(
        "dashboard.html",
        materials_count=materials_count,
        products_count=products_count,
        recent_products=recent_products,
        recent_materials=recent_materials,
    )
