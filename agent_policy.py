"""Vorgaben, Prüfung und Rangfolge des Einkaufsagenten (ohne Sprachmodell, ohne MCP).

Aufteilung:
- agent_policy.py (diese Datei) reine Regeln: Was verlangt der Auftrag, welches Angebot
                  erfüllt es, welches passt am besten?
- agent_llm.py    Anbindung des Sprachmodells.
- agent.py        Ablauf, MCP-Client, Ausgabe und Laufprotokoll.

Der Agent steht für einen fremden Assistenten. Er kennt deshalb nur die Antworten der
MCP-Tools und importiert bewusst nichts aus catalog.py oder mcp_tools.py. Die Angebote aus
Variante A und B werden hier auf dieselbe Form gebracht.
"""

import difflib
import math
import re
from dataclasses import asdict, dataclass, field
from decimal import ROUND_HALF_UP, Decimal

# Merkmale, die der Shop über get_product_details bzw. get_offers liefert.
NUMBER_ATTRIBUTES = ("capacity_mah", "max_single_usb_c_output_w", "usb_c_output_ports",
                     "usb_a_output_ports", "weight_g", "wireless_output_w")
BOOL_ATTRIBUTES = ("integrated_usb_c_cable", "extra_usb_c_cable_included")
TEXT_ATTRIBUTES = ("color",)
ATTRIBUTES = NUMBER_ATTRIBUTES + BOOL_ATTRIBUTES + TEXT_ATTRIBUTES

LABELS = {
    "capacity_mah": ("Kapazität", "mAh"),
    "max_single_usb_c_output_w": ("USB-C-Leistung", "W"),
    "usb_c_output_ports": ("USB-C-Ausgänge", ""),
    "usb_a_output_ports": ("USB-A-Ausgänge", ""),
    "weight_g": ("Gewicht", "g"),
    "wireless_output_w": ("kabellose Leistung", "W"),
    "integrated_usb_c_cable": ("integriertes USB-C-Kabel", ""),
    "extra_usb_c_cable_included": ("zusätzliches USB-C-Kabel", ""),
    "color": ("Farbe", ""),
    "total_price": ("Gesamtpreis", "€"),
    "delivery_time": ("Lieferzeit", "Werktage"),
    "seller_rating": ("Händlerbewertung", "von 5"),
}

# Kriterium -> True, wenn ein kleinerer Wert besser ist.
CRITERIA = {"total_price": True, "delivery_time": True, "seller_rating": False, "weight_g": True,
            "capacity_mah": False, "max_single_usb_c_output_w": False, "wireless_output_w": False}
WEIGHTS = {"hoch": 3, "mittel": 2, "niedrig": 1}


# ---------------------------------------------------------------------------
# Vorgaben (Policy)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Condition:
    attribute: str
    op: str  # min, max, equal
    value: float | bool | str

    def text(self) -> str:
        label, unit = LABELS[self.attribute]
        if isinstance(self.value, bool):
            return label if self.value else f"kein {label}"
        prefix = {"min": "mindestens ", "max": "höchstens ", "equal": ""}[self.op]
        value = self.value if isinstance(self.value, str) else format_number(self.value)
        return f"{label} {prefix}{value}{' ' + unit if unit else ''}"


@dataclass(frozen=True)
class RatingTradeoff:
    points: float
    cents: int


@dataclass
class Policy:
    product_name: str | None = None
    brand: str | None = None
    max_total_price_eur: float | None = None
    max_delivery_days: int | None = None
    min_seller_rating: float | None = None
    required: list[Condition] = field(default_factory=list)
    preferences: list[tuple[str, str]] = field(default_factory=list)  # (Kriterium, Gewicht)
    wishes: list[tuple[Condition, str]] = field(default_factory=list)  # weiche Merkmalswünsche
    uncheckable: list[str] = field(default_factory=list)  # gefordert, aber im Shop ohne Datenfeld
    ambiguities: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)  # Annahmen und Warnungen des Programms
    delivery_day_value_cents: int | None = None  # Aufpreis pro eingespartem Werktag
    clarification: str | None = None
    priority_order: list[str] = field(default_factory=list)  # Weitere Kriterien zählen bei Gleichstand.
    rating_tradeoff: RatingTradeoff | None = None

    @property
    def has_fixed_tradeoff(self) -> bool:
        return self.delivery_day_value_cents is not None or self.rating_tradeoff is not None

    def to_dict(self) -> dict:
        return asdict(self)


def _condition_schema(with_weight: bool) -> dict:
    properties = {
        "attribute": {"type": "string", "enum": list(ATTRIBUTES)},
        "op": {"type": "string", "enum": ["min", "max", "equal"]},
        "value": {"anyOf": [{"type": "number"}, {"type": "boolean"}, {"type": "string"}]},
    }
    if with_weight:
        properties["weight"] = {"type": "string", "enum": list(WEIGHTS)}
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def _nullable(kind: str) -> dict:
    return {"anyOf": [{"type": kind}, {"type": "null"}]}


POLICY_SCHEMA = {
    "type": "object",
    "properties": {
        "product_name": _nullable("string"),
        "brand": _nullable("string"),
        "max_total_price_eur": _nullable("number"),
        "max_delivery_days": _nullable("integer"),
        "min_seller_rating": _nullable("number"),
        "delivery_day_value_cents": _nullable("integer"),
        "required_attributes": {"type": "array", "items": _condition_schema(False)},
        "preferences": {"type": "array", "items": {
            "type": "object",
            "properties": {"criterion": {"type": "string", "enum": list(CRITERIA)},
                           "weight": {"type": "string", "enum": list(WEIGHTS)}},
            "required": ["criterion", "weight"], "additionalProperties": False}},
        "wished_attributes": {"type": "array", "items": _condition_schema(True)},
        "uncheckable_requirements": {"type": "array", "items": {"type": "string"}},
        "ambiguities": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}
POLICY_SCHEMA["required"] = list(POLICY_SCHEMA["properties"])

NUMBER_WORDS = {"ein": 1, "eine": 1, "einem": 1, "einen": 1, "einer": 1, "zwei": 2, "drei": 3,
                "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10,
                "morgen": 1, "übermorgen": 2}
DAY = r"(?:werk|arbeits)?tag(?:e[ns]?|s)?\b"
PER_DAY = re.compile(rf"(?:\b(?:pro|je|jed(?:en|em|er))\b|/)\s*"
                     rf"(?:(?:eingespart|früher|zusätzlich)\w*\s+)?{DAY}"
                     rf"|\b(?:1|ein(?:en|em)?)\s+{DAY}\s+(?:früher|schneller)\b", re.I)
MONEY_NUMBER = r"[+−-]?\d+(?:[.,]\d+)?|ein(?:e[rmn]?)?|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn"
MONEY_UNIT = r"€|(?:euro|eur|cent)\b"
MONEY = re.compile(rf"(?<![\w.,])({MONEY_NUMBER})\s*({MONEY_UNIT})", re.I)
MONEY_RANGE = re.compile(rf"(?<![\w.,])(?:{MONEY_NUMBER})\s*(?:bis|oder|[-–—])\s*"
                         rf"(?:{MONEY_NUMBER})\s*(?:{MONEY_UNIT})", re.I)
ORDER_CLAUSES = re.compile(r"(?<=[.!?;])\s+|\n+|\s+aber\s+|\s+und\s+(?=höchstens\b|maximal\b)", re.I)
RATING_STEP = re.compile(r"\b(?:um|pro|je)\s+(\d+(?:[.,]\d+)?)\s*(?:punkte?|bewertungspunkte?|sterne?)\b", re.I)
EQUAL_CRITERION = re.compile(
    r"\bbei\s+(?:gleich|identisch)\w*\s+(?:(?P<total_price>(?:gesamt)?preis\w*|kosten)"
    r"|(?P<seller_rating>(?:händler)?bewertung\w*)|(?P<delivery_time>lieferzeit\w*))\b", re.I)
TIE_PREFERENCES = {
    "total_price": re.compile(r"\b(?:günstig\w*|billig\w*|niedrig\w*\s+(?:gesamt)?preis\w*)\b", re.I),
    "delivery_time": re.compile(r"\b(?:schnell\w*|früher\w*|kürzer\w*\s+lieferzeit\w*)\b", re.I),
    "seller_rating": re.compile(r"\b(?:besser|höher|best)\w*\s+(?:(?:händler)?bewertung\w*|bewertet\w*)\b", re.I),
}
# Eine Farbe direkt vor "Powerbank" beschreibt das gesuchte Produkt: "eine schwarze Powerbank".
COLORS = {"schwarz": "Schwarz", "weiß": "Weiß", "weiss": "Weiß", "blau": "Blau", "grau": "Grau", "silber": "Silber",
          "rot": "Rot", "grün": "Grün", "gelb": "Gelb", "rosa": "Rosa", "pink": "Pink", "lila": "Lila",
          "orange": "Orange", "braun": "Braun", "beige": "Beige", "gold": "Gold"}
PRODUCT_COLOR = re.compile(rf"(?<![\w-])({'|'.join(COLORS)})(?:n|en)?(?:e[nmrs]?)?\s+power\s*bank", re.I)
SOFT_OR_OPEN = re.compile(r"\b(?:gerne?|liebsten|lieber|möglich\w*|vorzugsweise|bevorzugt\w*|idealerweise|"
                          r"kein\w*|nicht|oder|bzw|und)\b", re.I)


def numbers_in(text: str) -> set[float]:
    """Alle Zahlen eines Textes, in deutscher und englischer Schreibweise."""
    found: set[float] = set()
    for token in re.findall(r"\d+(?:[.,]\d+)*", text):
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", token):  # 20.000
            found.add(float(re.sub(r"[.,]", "", token)))
        elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", token):  # 1.234,50
            found.add(float(token.replace(".", "").replace(",", ".")))
        elif re.fullmatch(r"\d+(?:[.,]\d+)?", token):  # 23,90 oder 23.90
            found.add(float(token.replace(",", ".")))
        else:  # z. B. Datum: in Einzelteilen
            found.update(float(part) for part in re.findall(r"\d+", token))
    return found


def _literal_numbers(order: str) -> set[float]:
    numbers = numbers_in(order)
    numbers.update(NUMBER_WORDS[word] for word in re.findall(r"\w+", order.lower()) if word in NUMBER_WORDS)
    return numbers


def _numbers_in_order(order: str) -> set[float]:
    numbers = _literal_numbers(order)
    # "48 Stunden" -> 2 Tage, "20 Ah" -> 20000 mAh, "eine Woche" -> 5 Werktage
    numbers.update({math.ceil(number / 24) for number in numbers if number >= 24})
    numbers.update({number * 1000 for number in numbers if number <= 100})
    if "woche" in order.lower():
        numbers.update({5, 7})
    return numbers


def _read_condition(record: dict) -> Condition | None:
    """Übernimmt eine Bedingung nur, wenn Merkmal und Wertetyp zusammenpassen."""
    attribute, op, value = record["attribute"], record["op"], record["value"]
    if attribute in BOOL_ATTRIBUTES:
        if isinstance(value, str) and value.strip().lower() in ("true", "ja", "false", "nein"):
            value = value.strip().lower() in ("true", "ja")
        elif not isinstance(value, bool) and value in (0, 1):
            value = bool(value)
        return Condition(attribute, "equal", value) if isinstance(value, bool) else None
    if attribute in NUMBER_ATTRIBUTES:
        if isinstance(value, str):
            numbers = numbers_in(value)
            value = numbers.pop() if len(numbers) == 1 else None
        return Condition(attribute, op, value) if type(value) in (int, float) else None
    return Condition(attribute, "equal", value.strip()) if isinstance(value, str) and value.strip() else None


def _money_amounts(text: str) -> set[Decimal | None]:
    amounts: set[Decimal | None] = set()
    for token, unit in MONEY.findall(text.lower()):
        if re.search(r"[.,]\d{3,}$", token):
            amounts.add(None)  # Dezimal- und Tausendertrennzeichen sind hier mehrdeutig.
            continue
        number = Decimal(str(NUMBER_WORDS.get(token, token)).replace(",", ".").replace("−", "-"))
        amounts.add(number if unit == "cent" else 100 * number)
    return amounts


def _read_delivery_tradeoff(order: str, model_value: int | None) -> tuple[int | None, str | None, str]:
    """Ein eindeutiger Betrag im Auftrag hat Vorrang vor der Modellausgabe."""
    clauses = ORDER_CLAUSES.split(order.lower())
    tradeoff = [clause for clause in clauses if PER_DAY.search(clause)
                and re.search(r"\b(?:früher|schneller|eingespart|lieferzeit)\w*\b", clause)
                and (MONEY.search(clause) or re.search(r"\b(?:zahl\w*|aufpreis|mehrkosten|wert)\b", clause))]
    # Ohne Satz über frühere Lieferung hat das Modell den Aufpreis erfunden. Steht einer da, den die
    # Muster nicht lesen ("Für 2 € mehr zwei Tage früher"), fragt der Agent lieber nach.
    if not tradeoff and (model_value is None or not MONEY.search(order)
                         or not re.search(r"\b(?:früher|schneller|eingespart)\w*", order, re.I)):
        return None, None, order
    tradeoff_text = " ".join(tradeoff)
    amounts = _money_amounts(tradeoff_text)
    unclear_direction = re.search(
        r"\b(?:kein\w* aufpreis|keine mehrkosten|nicht bereit|rabatt|abzug|später\w*|langsamer\w*)\b", tradeoff_text)
    if len(amounts) == 1 and not MONEY_RANGE.search(tradeoff_text) and not unclear_direction:
        amount = amounts.pop()
        if amount is not None and amount >= 0 and amount == amount.to_integral_value():
            return int(amount), None, " ".join(clause for clause in clauses if clause not in tradeoff)
    return None, ("Wie viel dürfen Sie pro eingespartem Werktag mehr zahlen? "
                  "Bitte geben Sie den vollständigen Auftrag mit einem eindeutigen Betrag erneut ein."), order


def _read_rating_tradeoff(order: str) -> tuple[RatingTradeoff | None, str | None, str]:
    clauses = ORDER_CLAUSES.split(order)
    tradeoff = [clause for clause in clauses
                if re.search(r"\b(?:je|pro|jed\w*)\b", clause, re.I)
                and re.search(r"\b(?:(?:händler)?bewertung\w*|sterne?)\b", clause, re.I)
                and (MONEY.search(clause) or re.search(r"\b(?:zahl\w*|aufpreis|mehrkosten|wert)\b", clause, re.I))]
    if not tradeoff:
        return None, None, order
    text = " ".join(tradeoff)
    amounts = _money_amounts(text)
    steps = {Decimal(value.replace(",", ".")) for value in RATING_STEP.findall(text)}
    unclear_direction = re.search(r"\b(?:nicht bereit|schlechter\w*|rabatt|abzug|kein\w* aufpreis)\b", text, re.I)
    if len(amounts) == len(steps) == 1 and not MONEY_RANGE.search(text) and not unclear_direction:
        amount, points = amounts.pop(), steps.pop()
        if amount is not None and amount >= 0 and amount == amount.to_integral_value() and 0 < points <= 5:
            return RatingTradeoff(float(points), int(amount)), None, " ".join(clause for clause in clauses if clause not in tradeoff)
    return None, ("Welcher Aufpreis gilt für welche Verbesserung der Händlerbewertung? "
                  "Bitte geben Sie den vollständigen Auftrag mit einem eindeutigen Betrag und Bewertungsschritt erneut ein."), order


def _read_priority_order(order: str) -> list[str]:
    equal = EQUAL_CRITERION.search(order)
    if equal is None or equal.lastgroup is None:
        return []
    primary = equal.lastgroup
    clause = re.split(r"(?<=[.!?;])\s+|\n+", order[equal.end():], maxsplit=1)[0]
    secondary = [criterion for criterion, pattern in TIE_PREFERENCES.items()
                 if criterion != primary and pattern.search(clause)]
    return [primary, *secondary] if len(secondary) == 1 else [primary]


def _product_color(order: str) -> tuple[str, str] | None:
    """(Farbe, Fundstelle), wenn der Auftrag das gesuchte Produkt über seine Farbe beschreibt.

    Nicht bei Wunsch, Verneinung oder Auswahl im selben Satzteil ("am liebsten eine schwarze Powerbank",
    "keine weiße Powerbank", "eine graue oder schwarze Powerbank").
    """
    for found in PRODUCT_COLOR.finditer(order):
        clause = re.split(r"[.!?;,:]", order[:found.start()])[-1]
        if not SOFT_OR_OPEN.search(clause):
            return COLORS[found[1].lower()], found[0]
    return None


def read_policy(data: dict, order: str) -> Policy:
    """Macht aus der Modellausgabe geprüfte Vorgaben und notiert, was dabei auffällt."""
    policy = Policy(ambiguities=[text for text in data.get("ambiguities", []) if text.strip()],
                    uncheckable=[text for text in data.get("uncheckable_requirements", []) if text.strip()])

    # "Powerbank" ist die ganze Warengruppe und kein Modellname.
    name = re.sub(r"\bpower\s*banks?\b", "", data.get("product_name") or "", flags=re.I).strip(" -,\"„“")
    policy.product_name = name or None
    policy.brand = (data.get("brand") or "").strip() or None
    policy.rating_tradeoff, rating_question, remaining_order = _read_rating_tradeoff(order)
    model_day_value = None if policy.rating_tradeoff or rating_question else data.get("delivery_day_value_cents")
    policy.delivery_day_value_cents, delivery_question, other_clauses = _read_delivery_tradeoff(
        remaining_order, model_day_value)
    policy.clarification = rating_question or delivery_question
    if model_day_value is not None and policy.delivery_day_value_cents is None and not policy.clarification:
        policy.assumptions.append("Einen Aufpreis pro eingespartem Werktag nennt der Auftrag nicht. Er wurde ignoriert.")
    if not policy.has_fixed_tradeoff:
        policy.priority_order = _read_priority_order(order)

    in_order = _numbers_in_order(order)
    tradeoff_amounts = {policy.delivery_day_value_cents}
    if policy.rating_tradeoff:
        tradeoff_amounts.add(policy.rating_tradeoff.cents)

    def check_number(label: str, value: float) -> None:
        if float(value) not in in_order:
            policy.assumptions.append(f"{label} {format_number(value)} steht so nicht wörtlich im Auftrag. Bitte prüfen.")

    for key, label in (("max_total_price_eur", "Höchstpreis"), ("max_delivery_days", "Lieferfrist"),
                       ("min_seller_rating", "Mindestbewertung")):
        value = data.get(key)
        if value is None:
            continue
        if value < 0 or (value == 0 and key != "max_delivery_days"):
            policy.assumptions.append(f"{label} {format_number(value)} ist kein sinnvoller Wert und wurde ignoriert.")
            continue
        if (key == "min_seller_rating" and (policy.priority_order or policy.rating_tradeoff)
                and value not in _literal_numbers(other_clauses)):
            policy.assumptions.append(f"Mindestbewertung {format_number(value)} steht nicht im Auftrag und wurde verworfen.")
            continue
        if key == "max_total_price_eur" and policy.has_fixed_tradeoff:
            budget_cents = to_cents(value)
            if budget_cents in tradeoff_amounts and budget_cents not in _money_amounts(other_clauses):
                continue  # Der genannte Aufpreis ist kein Höchstpreis für das ganze Angebot.
        setattr(policy, key, value)
        check_number(label, value)

    for record in data.get("required_attributes", []):
        condition = _read_condition(record)
        if condition is None:
            policy.assumptions.append(f"Pflichtmerkmal nicht auswertbar: {record}")
        elif condition not in policy.required:
            policy.required.append(condition)
            if condition.attribute in NUMBER_ATTRIBUTES and condition.value not in (0, 1):
                check_number(LABELS[condition.attribute][0], condition.value)

    seen = set(policy.priority_order)
    if policy.has_fixed_tradeoff:
        seen.add("total_price")
    if policy.delivery_day_value_cents is not None:
        seen.add("delivery_time")
    if policy.rating_tradeoff:
        seen.add("seller_rating")
        if re.search(r"\blieferzeit\b[^.!?;]*\begal\b", order, re.I):
            seen.add("delivery_time")
    for record in data.get("preferences", []):
        if record["criterion"] not in seen:
            seen.add(record["criterion"])
            policy.preferences.append((record["criterion"], record["weight"]))
    for record in data.get("wished_attributes", []):
        condition = _read_condition(record)
        # Was schon Pflicht ist, unterscheidet die übrigen Angebote nicht mehr.
        if condition and condition not in policy.required and condition not in [w for w, _ in policy.wishes]:
            policy.wishes.append((condition, record["weight"]))

    # Modelle lesen "eine schwarze Powerbank" mitunter als Wunsch. Die Farbe ist dann aber verlangt.
    if found := _product_color(order):
        color, phrase = found
        same = lambda condition: condition.attribute == "color" and str(condition.value).casefold() == color.casefold()  # noqa: E731
        policy.wishes = [(condition, weight) for condition, weight in policy.wishes if not same(condition)]
        if not any(same(condition) for condition in policy.required):
            policy.required.append(Condition("color", "equal", color))
            policy.assumptions.append(f"„{phrase}“ beschreibt das gesuchte Produkt. Die Farbe {color} gilt als Pflicht.")

    if (not policy.priority_order and not policy.preferences and not policy.wishes
            and not policy.has_fixed_tradeoff and not policy.clarification):
        policy.preferences.append(("total_price", "hoch"))
        policy.assumptions.append("Keine Präferenz genannt. Unter den passenden Angeboten zählt der Gesamtpreis.")
    return policy


# ---------------------------------------------------------------------------
# Angebote aus Variante A und B in eine gemeinsame Form bringen
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Offer:
    offer_id: str
    product_id: str
    product_name: str
    brand: str | None
    seller: str | None
    price_cents: int | None
    shipping_cents: int | None
    delivery_days: tuple[int, int] | None  # (frühestens, spätestens) in Werktagen
    seller_rating: float | None
    in_stock: bool | None
    attributes: dict

    @property
    def total_cents(self) -> int | None:
        if self.price_cents is None or self.shipping_cents is None:
            return None
        return self.price_cents + self.shipping_cents

    def value(self, criterion: str) -> float | None:
        if criterion == "total_price":
            return self.total_cents
        if criterion == "delivery_time":
            return self.delivery_days[1] if self.delivery_days else None
        if criterion == "seller_rating":
            return self.seller_rating
        value = self.attributes.get(criterion)
        return value if type(value) in (int, float) else None


def to_cents(euro: float | None) -> int | None:
    return None if euro is None else int((Decimal(str(euro)) * 100).quantize(Decimal(1), ROUND_HALF_UP))


def normalize_offer(record: dict, details: dict) -> Offer:
    """Ein Angebot aus get_offers (A oder B) mit den Produktdaten aus get_product_details."""
    low, high = record.get("delivery_days_min"), record.get("delivery_days_max")
    return Offer(
        offer_id=record["offer_id"], product_id=details["product_id"],
        product_name=details.get("name") or details["product_id"], brand=details.get("brand"),
        seller=record.get("seller"), price_cents=to_cents(record.get("price_eur")),
        shipping_cents=to_cents(record.get("shipping_eur")),
        delivery_days=None if low is None or high is None else (low, high),
        seller_rating=record.get("seller_rating"),
        in_stock={"in_stock": True, "out_of_stock": False}.get(record.get("availability")),
        # Farbe und beigelegtes Kabel stehen am Angebot, technische Merkmale am Produkt.
        attributes={**(details.get("attributes") or {}), **(record.get("attributes") or {})},
    )


# ---------------------------------------------------------------------------
# Produkt erkennen
# ---------------------------------------------------------------------------

def _words(text: str | None) -> list[str]:
    return re.findall(r"\w+", (text or "").lower())


def match_products(policy: Policy, products: list[dict]) -> tuple[list[dict], str | None]:
    """Wählt die zum genannten Modell und zur Marke passenden Produkte; dazu ggf. ein Hinweis.

    Ein genauer Name gewinnt: "Travel 20" ist nicht "Travel 20 Pro".
    """
    if policy.brand:
        products = [p for p in products if _words(p.get("brand")) == _words(policy.brand)]
        if not products:
            return [], f"Die Marke „{policy.brand}“ gibt es im Shop nicht."
    if not policy.product_name:
        return products, None

    wanted = sorted(_words(policy.product_name))
    exact = [p for p in products if wanted in (
        sorted(_words(p["name"])), sorted(w for w in _words(p["name"]) if w not in _words(p.get("brand"))))]
    partial = [p for p in products if set(wanted) <= set(_words(f"{p['name']} {p.get('brand') or ''}"))]
    if exact:
        others = [p["name"] for p in partial if p not in exact]
        return exact, f"Ähnlich benannt, aber nicht gemeint: {', '.join(others)}." if others else None
    if len(partial) > 1:
        return partial, (f"„{policy.product_name}“ ist nicht eindeutig. Berücksichtigt wurden: "
                         f"{', '.join(p['name'] for p in partial)}.")
    if partial:
        return partial, None
    close = difflib.get_close_matches(policy.product_name, [p["name"] for p in products], n=2, cutoff=0.5)
    hint = f" Ähnlich heißen: {', '.join(close)}." if close else ""
    return [], f"Das Modell „{policy.product_name}“ gibt es im Shop nicht.{hint}"


# ---------------------------------------------------------------------------
# Harte Vorgaben prüfen
# ---------------------------------------------------------------------------

def _meets(condition: Condition, offer: Offer) -> tuple[bool, str]:
    label, unit = LABELS[condition.attribute]
    actual = offer.attributes.get(condition.attribute)
    if actual is None:  # unbekannt ist weder 0 noch false
        return False, f"{label}: keine Angabe"
    if isinstance(condition.value, bool):
        return actual is condition.value, f"{label}: {'ja' if actual else 'nein'}"
    if isinstance(condition.value, str):
        return str(actual).casefold() == condition.value.casefold(), f"{label}: {actual}"
    ok = {"min": actual >= condition.value, "max": actual <= condition.value,
          "equal": actual == condition.value}[condition.op]
    return ok, f"{label}: {format_number(actual)}{' ' + unit if unit else ''}"


def check_offer(offer: Offer, policy: Policy) -> tuple[list[str], list[str]]:
    """Gibt (erfüllte, verletzte) Vorgaben als lesbare Sätze zurück."""
    met, violated = [], []

    def add(ok: bool, text: str) -> None:
        (met if ok else violated).append(text)

    add(offer.in_stock is True, {True: "lieferbar", False: "ausverkauft", None: "Verfügbarkeit: keine Angabe"}[offer.in_stock])
    total = offer.total_cents
    if total is None and (policy.max_total_price_eur is not None or policy.has_fixed_tradeoff):
        add(False, "Gesamtpreis: keine Angabe")
    elif total is not None and policy.max_total_price_eur is not None:
        limit = to_cents(policy.max_total_price_eur)
        add(total <= limit, f"{format_euro(total)} inkl. Versand bei höchstens {format_euro(limit)}")
    if offer.delivery_days is None and (policy.max_delivery_days is not None or policy.delivery_day_value_cents is not None):
        add(False, "Lieferzeit: keine Angabe")
    elif offer.delivery_days is not None and policy.max_delivery_days is not None:
        add(offer.delivery_days[1] <= policy.max_delivery_days,
            f"Lieferung in {format_days(offer.delivery_days)} bei höchstens {policy.max_delivery_days}")
    if offer.seller_rating is None and (policy.min_seller_rating is not None or policy.rating_tradeoff):
        add(False, "Händlerbewertung: keine Angabe")
    elif offer.seller_rating is not None and policy.min_seller_rating is not None:
        add(offer.seller_rating >= policy.min_seller_rating,
            f"Händlerbewertung {format_number(offer.seller_rating)} bei mindestens {format_number(policy.min_seller_rating)}")
    for condition in policy.required:
        ok, actual = _meets(condition, offer)
        add(ok, f"{actual} (verlangt: {condition.text()})")
    return met, violated


# ---------------------------------------------------------------------------
# Rangfolge
# ---------------------------------------------------------------------------

def _tie_break(offer: Offer) -> tuple:
    # Gleichstand: Preis, dann Lieferzeit, dann Bewertung, zuletzt ID (damit das Ergebnis fest ist).
    inf = math.inf
    return (inf if offer.total_cents is None else offer.total_cents,
            offer.delivery_days[1] if offer.delivery_days else inf,
            -(offer.seller_rating or 0), offer.offer_id)


def _criterion_key(offer: Offer, criterion: str) -> int | float:
    value = offer.value(criterion)
    if value is None:
        return math.inf
    return value if CRITERIA[criterion] else -value


def _comparison_total(offer: Offer, policy: Policy) -> Decimal | None:
    if offer.total_cents is None:
        return None
    total = Decimal(offer.total_cents)
    if policy.delivery_day_value_cents is not None:
        if offer.delivery_days is None:
            return None
        total += policy.delivery_day_value_cents * (offer.delivery_days[1] - 1)
    if policy.rating_tradeoff:
        if offer.seller_rating is None:
            return None
        rating_gap = Decimal(5) - Decimal(str(offer.seller_rating))
        total += rating_gap * policy.rating_tradeoff.cents / Decimal(str(policy.rating_tradeoff.points))
    return total


def rank(offers: list[Offer], policy: Policy) -> list[tuple[int | float, Offer]]:
    """Gewichtete Summe: je Kriterium 1 für den besten, 0 für den schlechtesten Wert im Feld.

    Eine ausdrückliche Prioritätsreihenfolge entscheidet vor den gewichteten Vorlieben.
    Bei einem festen Aufpreis ist der Vergleichswert in Cent.
    Verglichen wird nur unter den Angeboten, die alle harten Vorgaben erfüllen.
    Unbekannte Werte bekommen 0 Punkte.
    """
    total_weight = (sum(WEIGHTS[w] for _, w in policy.preferences) + sum(WEIGHTS[w] for _, w in policy.wishes)) or 1
    scores = {offer.offer_id: 0.0 for offer in offers}
    for criterion, weight in policy.preferences:
        known = [offer.value(criterion) for offer in offers if offer.value(criterion) is not None]
        if not known:
            continue
        low, high = min(known), max(known)
        for offer in offers:
            value = offer.value(criterion)
            if value is None:
                continue
            share = 1.0 if high == low else (value - low) / (high - low)
            if CRITERIA[criterion] and high != low:
                share = 1 - share
            scores[offer.offer_id] += share * WEIGHTS[weight]
    for condition, weight in policy.wishes:
        for offer in offers:
            if _meets(condition, offer)[0]:
                scores[offer.offer_id] += WEIGHTS[weight]
    ranked = [(round(scores[offer.offer_id] / total_weight, 6), offer) for offer in offers]
    if policy.has_fixed_tradeoff:
        costs = [(cost, score, offer) for score, offer in ranked
                 if (cost := _comparison_total(offer, policy)) is not None]
        if policy.rating_tradeoff and policy.delivery_day_value_cents is None:
            costs.sort(key=lambda item: (item[0], -item[1], item[2].total_cents, item[2].offer_id))
        else:
            costs.sort(key=lambda item: (item[0], -item[1], _tie_break(item[2])))
        return [(int(cost.quantize(Decimal(1), ROUND_HALF_UP)), offer) for cost, _, offer in costs]
    return sorted(ranked, key=lambda item: (tuple(_criterion_key(item[1], key) for key in policy.priority_order),
                                           -item[0], _tie_break(item[1])))


# ---------------------------------------------------------------------------
# Formatierung
# ---------------------------------------------------------------------------

def format_euro(cents: int | None) -> str:
    if cents is None:
        return "keine Angabe"
    return f"{cents // 100},{cents % 100:02d} €"


def format_number(value: float) -> str:
    if float(value).is_integer():
        return f"{int(value):,}".replace(",", ".")
    return f"{value:g}".replace(".", ",")


def format_days(days: tuple[int, int] | None) -> str:
    if days is None:
        return "keine Angabe"
    low, high = days
    if low == high:
        return f"{low} Werktag" if low == 1 else f"{low} Werktagen"
    return f"{low} bis {high} Werktagen"
