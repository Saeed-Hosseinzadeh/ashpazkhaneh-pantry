"""Approximate display conventions; canonical recipe units remain authoritative."""
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction


PERSIAN = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")
PARTS = {
    (1, 8): "یک‌هشتم", (1, 6): "یک‌ششم", (1, 4): "یک‌چهارم",
    (1, 3): "یک‌سوم", (1, 2): "نیم", (2, 3): "دوسوم", (3, 4): "سه‌چهارم",
}
# Kitchen estimates for net edible pieces. Variety and trimming affect weight.
PIECES = {"potato": (150, 75), "onion": (100, 50), "tomato": (120, 60),
          "zucchini": (180, 90)}
# Approximate grams per level 5 ml spoon; no conversion for coarse salt.
SPICES = {"salt": Decimal("6"), "turmeric": Decimal("3"), "cinnamon": Decimal("2.6"),
          "black_pepper": Decimal("2.3")}
# Editorial rounded portions for a loosely filled, level 250 ml measuring cup.
CUP_GRAMS = {"rice": 200, "green_lentils": 200, "lentil_dry": 200,
             "pinto_bean_cooked": 180, "chickpea_cooked": 170}


def amount(value):
    if value < Decimal("0.125"):
        return "کمتر از یک‌هشتم"
    whole, remainder = divmod(Fraction(value), 1)
    choices = [Fraction(0), *(Fraction(*pair) for pair in PARTS), Fraction(1)]
    part = min(choices, key=lambda fraction: abs(fraction - remainder))
    if part == 1:
        whole += 1
        part = 0
    if not part:
        return str(whole).translate(PERSIAN)
    words = PARTS[(part.numerator, part.denominator)]
    return f"{str(whole).translate(PERSIAN)} و {words}" if whole else words


def household(recipe, item, servings):
    key = item["key"]
    base = Decimal(str(item["qty"]))
    # Pan coverage depends on surface area and batch count. Multiplying oil by
    # the number of guests contradicts the vessel guidance on the same page.
    if key == "oil":
        return f"در نسخهٔ پایه حدود {amount(base / 5)} قاشق چای‌خوری؛ کف ظرف هر نوبت را نازک چرب کن"
    value = base * servings / recipe["servings"]
    if key in PIECES:
        medium, small = PIECES[key]
        def pieces(weight):
            count = value / weight
            if count < Decimal("0.25"):
                return "کمتر از یک‌چهارم"
            if count < Decimal("0.375"):
                return "یک‌چهارم"
            halves = (count * 2).to_integral_value(rounding=ROUND_HALF_UP)
            return amount(halves / 2)
        return f"حدود {pieces(medium)} عدد متوسط یا {pieces(small)} عدد کوچک"
    if key in CUP_GRAMS:
        return f"حدود {amount(value / CUP_GRAMS[key])} لیوان سرصاف"
    if key in SPICES:
        qualifier = " نمک ریز" if key == "salt" else ""
        return f"حدود {amount(value / SPICES[key])} قاشق چای‌خوری سرصاف{qualifier}؛ کم‌کم اضافه کن"
    if key == "water":
        if recipe["id"] in {"IRP-01", "IRP-06", "IRP-07"}:
            cups = base / 250
            return f"در نسخهٔ پایه حدود {amount(cups)} لیوان؛ برای نفرات انتخابی طبق اندازهٔ ظرف آب بریز"
        if value < 60:
            return f"حدود {amount(value / 5)} قاشق چای‌خوری ({amount(value / 250)} لیوان)؛ آب را مرحله‌ای تنظیم کن"
        return f"حدود {amount(value / 250)} لیوان؛ آب را مرحله‌ای تنظیم کن"
    if key == "wheat_flour":
        return f"حدود {amount(value / 8)} قاشق غذاخوری آرد سرصاف"
    return ""
