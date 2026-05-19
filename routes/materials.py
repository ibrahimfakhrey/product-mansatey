from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from extensions import db
from models import Material, ProductRecipe, ALL_UNITS, UNIT_LABELS_AR

bp = Blueprint("materials", __name__, url_prefix="/materials")


def _get_or_404(material_id):
    m = Material.query.filter_by(id=material_id, company_id=current_user.company_id).first()
    if not m:
        abort(404)
    return m


@bp.route("/")
@login_required
def list_view():
    show_inactive = request.args.get("inactive") == "1"
    q = Material.query.filter_by(company_id=current_user.company_id)
    if not show_inactive:
        q = q.filter_by(is_active=True)
    materials = q.order_by(Material.name.asc()).all()
    return render_template(
        "materials/list.html",
        materials=materials,
        unit_labels=UNIT_LABELS_AR,
        show_inactive=show_inactive,
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new_view():
    if request.method == "POST":
        return _save(None)
    return render_template(
        "materials/form.html",
        material=None,
        units=sorted(ALL_UNITS),
        unit_labels=UNIT_LABELS_AR,
    )


@bp.route("/<int:material_id>/edit", methods=["GET", "POST"])
@login_required
def edit_view(material_id):
    material = _get_or_404(material_id)
    if request.method == "POST":
        return _save(material)
    return render_template(
        "materials/form.html",
        material=material,
        units=sorted(ALL_UNITS),
        unit_labels=UNIT_LABELS_AR,
    )


def _save(material):
    name = (request.form.get("name") or "").strip()
    purchase_unit = (request.form.get("purchase_unit") or "").strip()
    purchase_price_raw = request.form.get("purchase_price")
    purchase_quantity_raw = request.form.get("purchase_quantity")

    errors = []
    if not name:
        errors.append("اسم الخامة مطلوب.")
    if purchase_unit not in ALL_UNITS:
        errors.append("وحدة الشراء غير صالحة.")
    try:
        price = Decimal(purchase_price_raw)
        if price <= 0:
            errors.append("سعر الشراء يجب أن يكون أكبر من صفر.")
    except (InvalidOperation, TypeError):
        errors.append("سعر الشراء غير صالح.")
        price = None
    try:
        qty = Decimal(purchase_quantity_raw)
        if qty <= 0:
            errors.append("كمية الشراء يجب أن تكون أكبر من صفر.")
    except (InvalidOperation, TypeError):
        errors.append("كمية الشراء غير صالحة.")
        qty = None

    if errors:
        for e in errors:
            flash(e, "error")
        return render_template(
            "materials/form.html",
            material=material,
            units=sorted(ALL_UNITS),
            unit_labels=UNIT_LABELS_AR,
            form_data=request.form,
        )

    if material is None:
        material = Material(company_id=current_user.company_id)
        db.session.add(material)
    material.name = name
    material.purchase_unit = purchase_unit
    material.purchase_price = price
    material.purchase_quantity = qty
    db.session.commit()
    flash("تم حفظ الخامة بنجاح.", "success")
    return redirect(url_for("materials.list_view"))


@bp.route("/<int:material_id>/toggle", methods=["POST"])
@login_required
def toggle_view(material_id):
    material = _get_or_404(material_id)
    material.is_active = not material.is_active
    db.session.commit()
    flash(
        "تم تفعيل الخامة." if material.is_active else "تم إيقاف الخامة.",
        "success",
    )
    return redirect(url_for("materials.list_view", inactive=request.args.get("inactive")))


@bp.route("/<int:material_id>/delete", methods=["POST"])
@login_required
def delete_view(material_id):
    material = _get_or_404(material_id)
    used_in = ProductRecipe.query.filter_by(material_id=material.id).count()
    if used_in > 0:
        flash(
            f"الخامة مستخدمة في {used_in} منتج. استخدم إيقاف التفعيل بدلاً من الحذف.",
            "error",
        )
        return redirect(url_for("materials.list_view"))
    db.session.delete(material)
    db.session.commit()
    flash("تم حذف الخامة.", "success")
    return redirect(url_for("materials.list_view"))
