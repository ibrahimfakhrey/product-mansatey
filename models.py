from datetime import datetime
from decimal import Decimal
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import UniqueConstraint
from extensions import db, login_manager


WEIGHT_UNITS = {"kg", "gram"}
VOLUME_UNITS = {"liter", "ml"}
COUNT_UNITS = {"piece"}
ALL_UNITS = WEIGHT_UNITS | VOLUME_UNITS | COUNT_UNITS

UNIT_LABELS_AR = {
    "kg": "كجم",
    "gram": "جرام",
    "liter": "لتر",
    "ml": "مل",
    "piece": "قطعة",
}


def unit_category(unit):
    if unit in WEIGHT_UNITS:
        return "weight"
    if unit in VOLUME_UNITS:
        return "volume"
    if unit in COUNT_UNITS:
        return "count"
    return None


class Company(db.Model):
    __tablename__ = "companies"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    users = db.relationship("User", backref="company", lazy=True, cascade="all, delete-orphan")
    materials = db.relationship("Material", backref="company", lazy=True, cascade="all, delete-orphan")
    products = db.relationship("Product", backref="company", lazy=True, cascade="all, delete-orphan")
    product_categories = db.relationship("ProductCategory", backref="company", lazy=True, cascade="all, delete-orphan")
    settings = db.relationship("PricingSettings", backref="company", uselist=False, cascade="all, delete-orphan")


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(20), default="owner", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw, method="pbkdf2:sha256")

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)


@login_manager.user_loader
def load_user(uid):
    return db.session.get(User, int(uid))


class Material(db.Model):
    __tablename__ = "materials"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    purchase_unit = db.Column(db.String(10), nullable=False)
    purchase_price = db.Column(db.Numeric(12, 4), nullable=False)
    purchase_quantity = db.Column(db.Numeric(12, 4), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    recipes = db.relationship("ProductRecipe", backref="material", lazy=True)

    @property
    def unit_cost(self):
        if not self.purchase_quantity or Decimal(self.purchase_quantity) == 0:
            return Decimal("0")
        return (Decimal(self.purchase_price) / Decimal(self.purchase_quantity)).quantize(Decimal("0.0001"))

    @property
    def category(self):
        return unit_category(self.purchase_unit)


class ProductCategory(db.Model):
    __tablename__ = "product_categories"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    products = db.relationship("Product", backref="category", lazy=True)

    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_category_company_name"),)


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("product_categories.id", ondelete="SET NULL"), nullable=True, index=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    additional_cost_fixed = db.Column(db.Numeric(12, 4), default=0, nullable=False)
    additional_cost_pct = db.Column(db.Numeric(6, 2), default=0, nullable=False)
    profit_percentage = db.Column(db.Numeric(6, 2), default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    recipes = db.relationship("ProductRecipe", backref="product", lazy=True, cascade="all, delete-orphan")


class ProductRecipe(db.Model):
    __tablename__ = "product_recipes"
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    material_id = db.Column(db.Integer, db.ForeignKey("materials.id"), nullable=False)
    used_quantity = db.Column(db.Numeric(12, 4), nullable=False)
    used_unit = db.Column(db.String(10), nullable=False)


class PricingSettings(db.Model):
    __tablename__ = "pricing_settings"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, unique=True)
    currency_code = db.Column(db.String(10), default="EGP", nullable=False)
    currency_symbol = db.Column(db.String(10), default="ج.م", nullable=False)
    default_profit_pct = db.Column(db.Numeric(6, 2), default=30, nullable=False)
