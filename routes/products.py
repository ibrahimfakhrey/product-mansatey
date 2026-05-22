from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import Product, ProductRecipe, ProductCategory, Material, ALL_UNITS, UNIT_LABELS_AR, unit_category
from utils import compute_product_totals

bp = Blueprint("products", __name__, url_prefix="/products")


def _get_or_404(product_id):
    p = Product.query.filter_by(id=product_id, company_id=current_user.company_id).first()
    if not p:
        abort(404)
    return p


def _active_materials():
    return (
        Material.query.filter_by(company_id=current_user.company_id, is_active=True)
        .order_by(Material.name.asc())
        .all()
    )


def _settings():
    return current_user.company.settings


def _categories():
    return (
        ProductCategory.query.filter_by(company_id=current_user.company_id)
        .order_by(ProductCategory.name.asc())
        .all()
    )


@bp.route("/")
@login_required
def list_view():
    products = (
        Product.query.filter_by(company_id=current_user.company_id, is_active=True)
        .order_by(Product.name.asc())
        .all()
    )
    rows = []
    for p in products:
        totals = compute_product_totals(p)
        rows.append({"product": p, "totals": totals})
    return render_template(
        "products/list.html",
        rows=rows,
        categories=_categories(),
        settings=_settings(),
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new_view():
    if request.method == "POST":
        return _save(None)
    settings = _settings()
    return render_template(
        "products/form.html",
        product=None,
        materials=_active_materials(),
        categories=_categories(),
        units=sorted(ALL_UNITS),
        unit_labels=UNIT_LABELS_AR,
        default_profit=settings.default_profit_pct,
        settings=settings,
    )


@bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_view(product_id):
    product = _get_or_404(product_id)
    if request.method == "POST":
        return _save(product)
    return render_template(
        "products/form.html",
        product=product,
        materials=_active_materials(),
        categories=_categories(),
        units=sorted(ALL_UNITS),
        unit_labels=UNIT_LABELS_AR,
        default_profit=_settings().default_profit_pct,
        settings=_settings(),
    )


@bp.route("/categories/new", methods=["POST"])
@login_required
def category_create():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("اسم المجموعة مطلوب.", "error")
        return redirect(url_for("products.list_view"))
    cat = ProductCategory(company_id=current_user.company_id, name=name)
    db.session.add(cat)
    try:
        db.session.commit()
        flash("تمت إضافة المجموعة.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("هذه المجموعة موجودة بالفعل.", "error")
    return redirect(url_for("products.list_view"))


@bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@login_required
def category_delete(category_id):
    cat = ProductCategory.query.filter_by(
        id=category_id, company_id=current_user.company_id
    ).first()
    if not cat:
        abort(404)
    db.session.delete(cat)
    db.session.commit()
    flash("تم حذف المجموعة.", "success")
    return redirect(url_for("products.list_view"))


@bp.route("/<int:product_id>")
@login_required
def detail_view(product_id):
    product = _get_or_404(product_id)
    totals = compute_product_totals(product)
    return render_template(
        "products/detail.html",
        product=product,
        totals=totals,
        unit_labels=UNIT_LABELS_AR,
        settings=_settings(),
    )


@bp.route("/<int:product_id>/delete", methods=["POST"])
@login_required
def delete_view(product_id):
    product = _get_or_404(product_id)
    product.is_active = False
    db.session.commit()
    flash("تم إيقاف المنتج.", "success")
    return redirect(url_for("products.list_view"))


@bp.route("/<int:product_id>/set-category", methods=["POST"])
@login_required
def set_category(product_id):
    product = _get_or_404(product_id)
    raw = (request.form.get("category_id") or "").strip()
    if not raw:
        product.category_id = None
    else:
        try:
            cid = int(raw)
        except ValueError:
            abort(400)
        cat = ProductCategory.query.filter_by(
            id=cid, company_id=current_user.company_id
        ).first()
        if not cat:
            abort(404)
        product.category_id = cat.id
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return ("", 204)
    return redirect(url_for("products.list_view"))


def _dec(value, default=Decimal("0")):
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError):
        return default


def _save(product):
    name = (request.form.get("name") or "").strip()
    description = (request.form.get("description") or "").strip()
    additional_fixed = _dec(request.form.get("additional_cost_fixed"), Decimal("0"))
    additional_pct = _dec(request.form.get("additional_cost_pct"), Decimal("0"))
    profit_pct = _dec(request.form.get("profit_percentage"), Decimal("0"))

    category_id_raw = (request.form.get("category_id") or "").strip()
    category_id = None
    if category_id_raw:
        try:
            cid = int(category_id_raw)
            cat = ProductCategory.query.filter_by(
                id=cid, company_id=current_user.company_id
            ).first()
            if cat:
                category_id = cat.id
        except ValueError:
            pass

    material_ids = request.form.getlist("material_id")
    quantities = request.form.getlist("used_quantity")
    used_units = request.form.getlist("used_unit")

    errors = []
    if not name:
        errors.append("اسم المنتج مطلوب.")

    parsed_recipes = []
    for mid_raw, qty_raw, unit_raw in zip(material_ids, quantities, used_units):
        if not mid_raw:
            continue
        try:
            mid = int(mid_raw)
        except ValueError:
            continue
        material = Material.query.filter_by(
            id=mid, company_id=current_user.company_id, is_active=True
        ).first()
        if not material:
            errors.append("إحدى الخامات غير صالحة أو موقوفة.")
            continue
        try:
            qty = Decimal(qty_raw)
            if qty <= 0:
                errors.append(f"كمية المكون '{material.name}' يجب أن تكون أكبر من صفر.")
                continue
        except (InvalidOperation, TypeError):
            errors.append(f"كمية المكون '{material.name}' غير صالحة.")
            continue
        if unit_raw not in ALL_UNITS:
            errors.append(f"وحدة المكون '{material.name}' غير صالحة.")
            continue
        if unit_category(unit_raw) != unit_category(material.purchase_unit):
            errors.append(
                f"وحدة المكون '{material.name}' ({UNIT_LABELS_AR[unit_raw]}) "
                f"غير متوافقة مع وحدة الشراء ({UNIT_LABELS_AR[material.purchase_unit]})."
            )
            continue
        parsed_recipes.append({"material": material, "qty": qty, "unit": unit_raw})

    if not parsed_recipes:
        errors.append("يجب إضافة مكون واحد على الأقل.")

    if errors:
        for e in errors:
            flash(e, "error")
        return render_template(
            "products/form.html",
            product=product,
            materials=_active_materials(),
            categories=_categories(),
            units=sorted(ALL_UNITS),
            unit_labels=UNIT_LABELS_AR,
            default_profit=_settings().default_profit_pct,
            settings=_settings(),
            form_data=request.form,
        )

    if product is None:
        product = Product(company_id=current_user.company_id)
        db.session.add(product)
    product.name = name
    product.description = description
    product.category_id = category_id
    product.additional_cost_fixed = additional_fixed
    product.additional_cost_pct = additional_pct
    product.profit_percentage = profit_pct
    product.is_active = True

    db.session.flush()

    ProductRecipe.query.filter_by(product_id=product.id).delete()
    for r in parsed_recipes:
        db.session.add(ProductRecipe(
            product_id=product.id,
            material_id=r["material"].id,
            used_quantity=r["qty"],
            used_unit=r["unit"],
        ))

    db.session.commit()
    flash("تم حفظ المنتج بنجاح.", "success")
    return redirect(url_for("products.detail_view", product_id=product.id))
