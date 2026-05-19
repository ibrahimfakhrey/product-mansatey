from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from extensions import db

bp = Blueprint("settings", __name__, url_prefix="/settings")


CURRENCIES = [
    ("EGP", "ج.م", "جنيه مصري"),
    ("SAR", "ر.س", "ريال سعودي"),
    ("AED", "د.إ", "درهم إماراتي"),
    ("USD", "$", "دولار أمريكي"),
    ("EUR", "€", "يورو"),
]


@bp.route("/", methods=["GET", "POST"])
@login_required
def view():
    settings = current_user.company.settings
    if request.method == "POST":
        code = (request.form.get("currency_code") or "").strip().upper()
        match = next((c for c in CURRENCIES if c[0] == code), None)
        if not match:
            flash("العملة غير مدعومة.", "error")
            return redirect(url_for("settings.view"))
        try:
            profit = Decimal(request.form.get("default_profit_pct") or "0")
            if profit < 0:
                raise InvalidOperation
        except InvalidOperation:
            flash("نسبة الربح الافتراضية غير صالحة.", "error")
            return redirect(url_for("settings.view"))

        settings.currency_code = match[0]
        settings.currency_symbol = match[1]
        settings.default_profit_pct = profit
        db.session.commit()
        flash("تم حفظ الإعدادات.", "success")
        return redirect(url_for("settings.view"))

    return render_template("settings.html", settings=settings, currencies=CURRENCIES)
