from flask import Flask, abort, render_template

from catalog import FeatureValue, load_catalog


app = Flask(__name__)

MISSING = "Keine Angabe"
FEATURE_LABELS = {
    "brand": "Marke",
    "capacity_mah": "Kapazität",
    "max_single_usb_c_output_w": "Max. Leistung je USB-C-Ausgang",
    "usb_c_output_ports": "USB-C-Ausgänge",
    "usb_a_output_ports": "USB-A-Ausgänge",
    "weight_g": "Gewicht",
    "wireless_output_w": "Kabellose Ausgangsleistung",
    "integrated_usb_c_cable": "Integriertes USB-C-Kabel",
    "color": "Farbe",
    "extra_usb_c_cable_included": "Zusätzliches USB-C-Kabel",
}
FEATURE_UNITS = {
    "capacity_mah": "mAh",
    "max_single_usb_c_output_w": "W",
    "weight_g": "g",
    "wireless_output_w": "W",
}
GERMAN_NUMBER_SEPARATORS = str.maketrans(",.", ".,")


@app.template_filter("euro")
def format_euro(cents: int | None) -> str:
    if cents is None:
        return MISSING
    euros, remainder = divmod(cents, 100)
    return f"{euros:,}".replace(",", ".") + f",{remainder:02d} €"


@app.template_filter("delivery")
def format_delivery(days: tuple[int, int] | None) -> str:
    if days is None:
        return MISSING
    earliest, latest = days
    if earliest == latest:
        return f"{earliest} Werktag" if earliest == 1 else f"{earliest} Werktage"
    return f"{earliest}–{latest} Werktage"


@app.template_filter("rating")
def format_rating(rating: float | None) -> str:
    if rating is None:
        return MISSING
    score = f"{rating:g}".replace(".", ",")
    return f"{score} von 5"


@app.template_filter("availability")
def format_availability(in_stock: bool | None) -> str:
    if in_stock is None:
        return MISSING
    return "Lieferbar" if in_stock else "Ausverkauft"


@app.template_filter("feature_label")
def feature_label(key: str) -> str:
    return FEATURE_LABELS.get(key, key.replace("_", " "))


@app.template_filter("feature_value")
def format_feature_value(value: FeatureValue, key: str) -> str:
    if value is None or value == "":
        return MISSING
    if isinstance(value, bool):
        return "Ja" if value else "Nein"
    if isinstance(value, (int, float)):
        number = f"{value:,}".translate(GERMAN_NUMBER_SEPARATORS)
        unit = FEATURE_UNITS.get(key)
        return f"{number} {unit}" if unit else number
    return value


@app.get("/")
def overview():
    catalog = load_catalog()
    return render_template("overview.html", catalog=catalog)


@app.get("/produkte/<product_id>")
def product_detail(product_id: str):
    catalog = load_catalog()
    product = catalog.products.get(product_id)
    if product is None:
        abort(404)
    return render_template("product.html", product=product, offers=catalog.offers_for(product_id))


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404
