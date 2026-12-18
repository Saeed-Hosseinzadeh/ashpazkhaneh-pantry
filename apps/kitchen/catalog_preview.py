"""Read-only views for the isolated, local JSON catalog preview."""
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from urllib.parse import urlencode

from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from data.dataset_pilot.pantry_probe import ROOT, evaluate

from .preview_measures import PERSIAN, amount, household



# Pin the preview to the reviewed bytes, including each file's line endings.
FILES = {
    "pan.json": "64b5cf7b8acceed1b8a8b424a11933433cba82f9affc5d82eaa138a2551ed2cb",
    "rice.json": "ab0594092472b4bca943831cafedccebbf2446493c46f3ca2d82f40d5b486054",
    "legumes.json": "9d0c5ac25835d87751be9a8e804ccca9ce173cc85e13f196f160f99b25d504b6",
}



# Keep asset names independent of request parameters and catalog ordering.
PHOTOS = {f"IRP-{index:02}": f"irp-{index:02}.jpg" for index in range(1, 11)}
CARD_PHOTOS = {rid: filename.replace(".jpg", "-card.jpg") for rid, filename in PHOTOS.items()}


def load_catalog():
    records = []
    for filename, checksum in FILES.items():
        data = (ROOT / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("catalog checksum mismatch")
        records.extend(json.loads(data.decode("utf-8-sig")))
    return sorted(records, key=lambda recipe: recipe["id"])


# Shopping names cover ingredients people can select. Recipe details keep the
# full preparation descriptions, including cooked and drained weights.
PANTRY_LABELS = {
    "potato": "سیب‌زمینی",
    "onion": "پیاز",
    "egg": "تخم‌مرغ",
    "tomato": "گوجه‌فرنگی",
    "tomato_paste": "رب گوجه",
    "rice": "برنج",
    "leek_chive": "تره",
    "toasted_pilaf_noodles": "رشته پلویی",
    "lentil_dry": "عدس قهوه‌ای",
    "green_lentils": "عدس سبز",
    "pinto_bean_dry": "لوبیا چیتی",
    "pinto_bean_cooked": "لوبیا چیتی آماده",
    "chickpea_dry": "نخود",
    "chickpea_cooked": "نخود آماده",
    "black_pepper": "فلفل سیاه",
    "milk": "شیر",
    "yogurt": "ماست",
    "bread": "نان",
    "garlic": "سیر",
    "carrot": "هویج",
    "eggplant": "بادمجان",
}

# A dry ingredient can explain a preparation step, but it cannot count as
# ready stock. The recipe weights and cooking times start after draining.
DRY_ALTERNATIVES = {
    "chickpea_cooked": "chickpea_dry",
    "pinto_bean_cooked": "pinto_bean_dry",
}


def request_state(request, recipe_id=None):
    try:
        recipes = load_catalog()
    except (OSError, ValueError):
        return HttpResponse("نسخهٔ بررسی‌شدهٔ کاتالوگ در دسترس نیست.", status=503)
    by_id = {r["id"]: r for r in recipes}
    if recipe_id is not None and recipe_id not in by_id:
        raise Http404
    names = {i["key"]: i["name"] for r in recipes for i in r["ingredients"]}
    names.pop("water")
    names.update(PANTRY_LABELS)
    selected = sorted(set(request.GET.getlist("ingredient")))
    raw = request.GET.get("servings", str(by_id[recipe_id]["servings"]) if recipe_id else "2")
    if (len(request.GET.getlist("servings")) > 1 or len(raw) > 3 or not raw.isdecimal()
            or not 1 <= int(raw) <= 100 or not set(selected).issubset(names)):
        return HttpResponseBadRequest("تعداد نفرات یا مواد انتخاب‌شده معتبر نیست.")
    submitted = request.GET.get("search") == "1" or bool(selected)
    params = {"servings": int(raw), "ingredient": selected}
    if submitted:
        params["search"] = "1"
    return recipes, by_id, names, selected, submitted, params


def shortage_rows(recipe, missing, names, selected, servings):
    """Keep the recipe's ingredient order and use the same measures as detail."""
    rows = []
    for item in recipe["ingredients"]:
        key = item["key"]
        if key not in missing:
            continue
        dry = DRY_ALTERNATIVES.get(key)
        rows.append({
            "name": names[key],
            "amount": household(recipe, item, servings) or quantity(recipe, item, servings),
            "prepare": names[dry] if dry in selected else None,
        })
    return rows


@require_safe
def home(request):
    state = request_state(request)
    if isinstance(state, HttpResponse):
        return state
    recipes, by_id, names, selected, submitted, params = state
    ingredients = [{"key": k, "name": n, "selected": k in selected, "ready": k in DRY_ALTERNATIVES}
                   for k, n in sorted(names.items(), key=lambda item: item[1])]
    catalog = {}
    for recipe in recipes:
        rid = recipe["id"]
        url = reverse("preview-detail", args=[rid]) + "?" + urlencode(params, doseq=True)
        catalog[rid] = {"id": rid, "name": recipe["name"], "intro": recipe["intro"],
                        "url": url, "photo": CARD_PHOTOS.get(rid)}
    results = []
    for row in evaluate(recipes, selected):
        rid = row["id"]
        shortages = shortage_rows(by_id[rid], row["missing"], names, selected, params["servings"])
        results.append({**catalog[rid], "missing": [names[k] for k in row["missing"]],
                        "shortages": shortages})
    exact_count = sum(not r["missing"] for r in results)
    return render(request, "kitchen/catalog_preview_home.html", {
        "ingredients": ingredients, "results": results, "catalog": list(catalog.values()),
        "servings": params["servings"], "selected_keys": selected, "submitted": submitted,
        "exact_count": exact_count, "partial_count": len(results) - exact_count,
        "declined": submitted and request.GET.get("none") == "1",
        "none_url": reverse("preview-home") + "?" + urlencode({**params, "none": "1"}, doseq=True),
    })


UNITS = {"count": "عدد", "ml": "میلی‌لیتر", "g": "گرم"}


def display_number(number):
    return format(number.normalize(), "f").translate(PERSIAN)


def quantity(recipe, item, servings):
    key = item["key"]
    base = Decimal(str(item["qty"]))
    value = base * servings / recipe["servings"]
    unit = UNITS[item["unit"]]
    if key == "oil" or (key == "water" and recipe["id"] in {"IRP-01", "IRP-06", "IRP-07"}):
        return f"بسته به ظرف؛ مبنای دستور برای {str(recipe['servings']).translate(PERSIAN)} نفر: {display_number(base)} {unit}"
    if key in {"turmeric", "salt", "dried_fenugreek", "cinnamon", "black_pepper"}:
        amount = display_number(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        return f"به ذائقه؛ راهنمای تقریبی {amount} {unit}"
    amount = display_number(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if key == "water" and recipe["id"] == "IRP-05":
        return f"برای کنار گذاشتن: حدود {amount} {unit}"
    if key == "water":
        return f"مقدار آغازین حدود {amount} {unit}؛ مرحله‌ای تنظیم کنید"
    return f"{amount} {unit}"


def ingredient_guidance(recipe, item, servings):
    if recipe["id"] != "IRP-05" or item["key"] != "water":
        return item["scale"]
    # Apply the two-thirds rule to the unrounded reserve. Tomato moisture
    # determines how much of the remaining water will actually be needed.
    first = Decimal(str(item["qty"])) * servings * 2 / (recipe["servings"] * 3)
    ml = display_number(first.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return (
        f"اول حدود {amount(first / 250)} لیوان ({ml} میلی‌لیتر) از این آب رو بریز. "
        "بقیه رو فقط اگه آب جذب شد و مغز برنج هنوز سفت بود، کم‌کم اضافه کن."
    )


@require_safe
def detail(request, recipe_id):
    state = request_state(request, recipe_id)
    if isinstance(state, HttpResponse):
        return state
    _, by_id, _, selected, submitted, params = state
    recipe = by_id[recipe_id].copy()
    recipe["photo"] = PHOTOS.get(recipe_id)
    servings = params["servings"]
    rows = []
    for item in recipe["ingredients"]:
        guidance = ingredient_guidance(recipe, item, servings)
        if item["key"] == "water":
            status = "آب در دسترس فرض شده"
        elif item["optional"]:
            status = "اختیاری"
        elif not submitted:
            status = "ضروری"
        elif item["key"] not in selected and DRY_ALTERNATIVES.get(item["key"]) in selected:
            status = "نیاز به آماده‌سازی"
            guidance = "اول حبوبات رو کامل بپز و آبکش کن، بعد مقدار لازم رو بردار. زمان این کار جداست."
        else:
            status = "موجود" if item["key"] in selected else "کمبود"
        rows.append({
            "name": item["name"],
            "quantity": quantity(recipe, item, servings),
            "household": household(recipe, item, servings),
            "guidance": guidance,
            "optional": item["optional"],
            "status": status,
        })

    return render(request, "kitchen/catalog_preview_detail.html", {
        "recipe": recipe, "ingredients": rows, "servings": servings, "selected_keys": selected,
        "submitted": submitted, "back_url": reverse("preview-home") + "?" + urlencode(params, doseq=True),
    })
