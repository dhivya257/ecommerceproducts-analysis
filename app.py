import csv
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, session, url_for

from static_data import rows

app = Flask(__name__)
app.secret_key = "change-this-secret-in-production"

ADMIN_EMAIL = "admin@ecommerce.com"
ADMIN_PASSWORD = "admin123"

BASE_DIR = Path(__file__).resolve().parent


def load_preloaded_dataset():
    """Return the static dataset embedded in the code."""
    if not rows:
        return [], [], "No data available"
    
    # Get all column names from the first row of data
    fieldnames = list(rows[0].keys())
    
    return fieldnames, rows, None


def _col_lower(rows, candidates):
    if not rows:
        return None
    keys = {k.lower(): k for k in rows[0].keys()}
    for c in candidates:
        if c in keys:
            return keys[c]
    for k_lower, orig in keys.items():
        for c in candidates:
            if c in k_lower:
                return orig
    return None


def _parse_float(val):
    if val is None or str(val).strip() == "":
        return 0.0
    try:
        return float(str(val).replace(",", ""))
    except ValueError:
        return 0.0


def compute_dashboard_stats(rows):
    """Aggregate metrics from product rows for dashboard cards."""
    if not rows:
        return {
            "total_sales": 0.0,
            "total_orders": 0,
            "total_products": 0,
            "good_products": 0,
            "bad_products": 0,
        }

    price_or_rev_key = _col_lower(
        rows, ("revenue", "amount", "total", "sales_total", "price")
    )
    reviews_key = _col_lower(rows, ("reviews",))
    sales_key = _col_lower(rows, ("sales", "units", "qty", "quantity", "volume", "orders"))
    rating_key = _col_lower(rows, ("rating", "stars", "score"))

    total_sales = 0.0
    total_orders = 0
    for row in rows:
        if price_or_rev_key and reviews_key:
            total_sales += _parse_float(row.get(price_or_rev_key)) * _parse_float(
                row.get(reviews_key)
            )
            total_orders += int(_parse_float(row.get(reviews_key)))
        elif price_or_rev_key:
            total_sales += _parse_float(row.get(price_or_rev_key))
            total_orders += 1
        elif sales_key:
            s = _parse_float(row.get(sales_key))
            total_sales += s
            total_orders += int(s)
        else:
            total_orders += 1

    if not price_or_rev_key and not sales_key:
        total_sales = 0.0
        total_orders = len(rows)

    total_products = len(rows)
    good_products = 0
    bad_products = 0
    if rating_key:
        for row in rows:
            r = _parse_float(row.get(rating_key))
            if r <= 0:
                continue
            if r >= 4.0:
                good_products += 1
            else:
                bad_products += 1

    return {
        "total_sales": round(total_sales, 2),
        "total_orders": total_orders,
        "total_products": total_products,
        "good_products": good_products,
        "bad_products": bad_products,
    }


def compute_prediction_summary(stats, rows):
    """Quality split for prediction summary (rating-based proxy)."""
    if stats is None or not rows:
        return None

    total = int(stats["total_products"])
    if total == 0:
        return None
    good = int(stats["good_products"])
    bad = int(stats["bad_products"])
    neutral = max(0, total - good - bad)
    rated = good + bad

    good_pct = round(100.0 * good / total, 1) if total else 0.0
    bad_pct = round(100.0 * bad / total, 1) if total else 0.0
    neutral_pct = round(100.0 * neutral / total, 1) if total else 0.0
    good_pct_rated = round(100.0 * good / rated, 1) if rated else 0.0
    bad_pct_rated = round(100.0 * bad / rated, 1) if rated else 0.0

    has_rating = _col_lower(rows, ("rating", "stars", "score")) is not None

    return {
        "good": good,
        "bad": bad,
        "neutral": neutral,
        "total": total,
        "rated": rated,
        "good_pct": good_pct,
        "bad_pct": bad_pct,
        "neutral_pct": neutral_pct,
        "good_pct_rated": good_pct_rated,
        "bad_pct_rated": bad_pct_rated,
        "has_rating": has_rating,
    }


def compute_ai_insight_details(stats, prediction_summary):
    """Structured copy for the expandable AI insights panel (rule-based from current data)."""
    if not stats:
        return []

    total = stats["total_products"]
    sales_val = stats["total_sales"]
    orders = stats["total_orders"]
    good = stats["good_products"]
    bad = stats["bad_products"]

    blocks = [
        {
            "title": "Revenue & demand synthesis",
            "body": (
                f"Across {total} catalog line(s), aggregated revenue totals approximately "
                f"₹{sales_val:,.0f} with combined sales volume of {orders:,} units. "
                "The model treats strong unit movement as a positive demand signal for the next review cycle."
            ),
        },
        {
            "title": "Quality concentration forecast",
            "body": (
                f"{good} SKU(s) are classified as high-confidence performers (rating ≥ 4.0), "
                f"representing the core set to prioritize in merchandising and replenishment."
                + (
                    f" {bad} SKU(s) are flagged for uplift or delisting review."
                    if bad
                    else " No SKUs fall below the quality threshold in the current snapshot."
                )
            ),
        },
    ]

    if prediction_summary:
        blocks.append(
            {
                "title": "Tier distribution outlook",
                "body": (
                    f"Predicted mix: {prediction_summary['good_pct']}% good, "
                    f"{prediction_summary['bad_pct']}% at-risk, "
                    f"{prediction_summary['neutral_pct']}% unrated or pending classification. "
                    "Unrated items should be enriched with reviews or sales history before automated promotion."
                ),
            }
        )
        if prediction_summary.get("rated", 0) > 0:
            blocks.append(
                {
                    "title": "Rated-subset confidence",
                    "body": (
                        f"Among {prediction_summary['rated']} rated SKU(s), the model estimates "
                        f"{prediction_summary['good_pct_rated']}% stable performers vs "
                        f"{prediction_summary['bad_pct_rated']}% requiring intervention—use this slice for A/B tests and pricing experiments."
                    ),
                }
            )

    blocks.append(
        {
            "title": "Next actions (simulated)",
            "body": (
                "Recommended sequence: (1) refresh ratings for unrated SKUs, "
                "(2) run margin checks on at-risk items, "
                "(3) double down on cross-sell bundles for top-rated categories. "
                "Replace this block with a real LLM or API response when available."
            ),
        }
    )

    return blocks


def build_top_product_performance(headers, rows, limit=None):
    """
    Sort catalog rows by performance (GMV when price×reviews exist, else revenue/price, etc.).
    Returns (headers, rows) using the exact CSV column order.
    If limit is None, returns every row (no cap).
    """
    if not headers or not rows:
        return [], []

    price_or_rev_key = _col_lower(
        rows, ("revenue", "amount", "total", "sales_total", "price")
    )
    reviews_key = _col_lower(rows, ("reviews",))
    sales_key = _col_lower(rows, ("sales", "units", "qty", "quantity", "volume", "orders"))
    rating_key = _col_lower(rows, ("rating", "stars", "score"))

    def sort_key(row):
        if price_or_rev_key and reviews_key:
            primary = _parse_float(row.get(price_or_rev_key)) * _parse_float(
                row.get(reviews_key)
            )
        elif price_or_rev_key:
            primary = _parse_float(row.get(price_or_rev_key))
        elif sales_key:
            primary = _parse_float(row.get(sales_key))
        else:
            primary = 0.0
        secondary = (
            _parse_float(row.get(reviews_key))
            if reviews_key
            else (_parse_float(row.get(sales_key)) if sales_key else 0.0)
        )
        tertiary = _parse_float(row.get(rating_key)) if rating_key else 0.0
        return (primary, secondary, tertiary)

    sorted_rows = sorted(rows, key=sort_key, reverse=True)
    if limit is not None:
        sorted_rows = sorted_rows[:limit]
    return headers, sorted_rows


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify({"health": "healthy"})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Invalid credentials. Please try again.",
        )

    return render_template("login.html", error=None)


@app.get("/dashboard")
def dashboard():
    # Admin-only: preloaded dataset, preview, analysis, and charts.
    if not session.get("is_admin"):
        return redirect(url_for("login"))
    headers, rows, dataset_error = load_preloaded_dataset()
    stats = compute_dashboard_stats(rows) if not dataset_error else None
    prediction_summary = compute_prediction_summary(stats, rows) if stats else None
    ai_insight_details = (
        compute_ai_insight_details(stats, prediction_summary) if stats else []
    )
    top_performance_headers, top_performance_rows = (
        build_top_product_performance(headers, rows)
        if not dataset_error
        else ([], [])
    )
    return render_template(
        "admin_dashboard.html",
        dataset_headers=headers,
        dataset_rows=rows,
        dataset_error=dataset_error,
        stats=stats,
        prediction_summary=prediction_summary,
        ai_insight_details=ai_insight_details,
        top_performance_headers=top_performance_headers,
        top_performance_rows=top_performance_rows,
    )


@app.get("/user_dashboard")
def user_dashboard():
    # Public user dashboard does not require login.
    headers, rows, dataset_error = load_preloaded_dataset()
    stats = compute_dashboard_stats(rows) if not dataset_error else None
    prediction_summary = compute_prediction_summary(stats, rows) if stats else None
    ai_insight_details = (
        compute_ai_insight_details(stats, prediction_summary) if stats else []
    )
    top_performance_headers, top_performance_rows = (
        build_top_product_performance(headers, rows, limit=5)
        if not dataset_error
        else ([], [])
    )

    recommended_key = _col_lower(rows, ("recommended", "recommend", "value_tier", "product_label"))
    rating_key = _col_lower(rows, ("rating", "stars", "score"))
    recommended_products = []
    if not dataset_error and recommended_key:
        recommended_products = [
            row for row in rows
            if str(row.get(recommended_key, "")).strip().lower() in ("yes", "true", "1", "recommended")
        ]
    if not recommended_products and not dataset_error and rating_key:
        recommended_products = sorted(
            rows,
            key=lambda r: _parse_float(r.get(rating_key)),
            reverse=True,
        )[:5]

    return render_template(
        "user_dashboard.html",
        dataset_error=dataset_error,
        recommended_products=recommended_products,
        ai_insight_details=ai_insight_details,
        top_performance_headers=top_performance_headers,
        top_performance_rows=top_performance_rows,
    )


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/upload-dataset")
def upload_dataset():
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True,host="0.0.0.0",port=5000)
