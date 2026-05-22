from flask import Flask
from sqlalchemy import inspect, text
from config import Config
from extensions import db, login_manager, csrf


def _ensure_product_category_column():
    inspector = inspect(db.engine)
    cols = {c["name"] for c in inspector.get_columns("products")}
    if "category_id" not in cols:
        with db.engine.begin() as conn:
            conn.execute(text("ALTER TABLE products ADD COLUMN category_id INTEGER REFERENCES product_categories(id) ON DELETE SET NULL"))


def create_app():
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from routes.main import bp as main_bp
    from routes.auth import bp as auth_bp
    from routes.materials import bp as materials_bp
    from routes.products import bp as products_bp
    from routes.settings import bp as settings_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(materials_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(settings_bp)

    with app.app_context():
        import models  # noqa: F401  (register models with SQLAlchemy)
        db.create_all()
        _ensure_product_category_column()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
