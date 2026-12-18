"""Compare explicitly hypothetical household baskets against the offline pilot."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASKETS = {
    "empty": [],
    "staples": ["oil", "salt"],
    "potato-eggs": ["potato", "onion", "oil", "egg"],
    "rice-onion": ["rice", "onion", "oil"],
    "lentils": ["lentil_dry", "onion", "potato", "oil"],
    "dry-chickpeas": ["tomato", "zucchini", "onion", "oil", "chickpea_dry"],
}


def evaluate(recipes, basket):
    """Rank by pantry coverage, then shortage count and stable recipe ID."""
    available = set(basket)
    results = []
    for recipe in recipes:
        required = {i["key"] for i in recipe["ingredients"]
                    if not i["optional"] and i["key"] != "water"}
        matched = required & available
        missing = required - available
        substantial = matched - {"oil", "salt"}
        if not substantial or len(missing) > 2:
            continue
        # Onion and oil alone would suggest a bean stew without beans or paste.
        # Keep close matches and dishes that genuinely need only these staples.
        if len(missing) == 2 and substantial == {"onion"}:
            continue
        results.append({"id": recipe["id"], "missing": sorted(missing),
                        "coverage": len(matched) / len(required)})
    return sorted(results, key=lambda r: (-r["coverage"], len(r["missing"]), r["id"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basket", nargs="*", help="Override scenarios with ingredient keys")
    args = parser.parse_args()
    recipes = []
    for name in ("pan", "rice", "legumes"):
        recipes.extend(json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8-sig")))
    baskets = BASKETS if args.basket is None else {"custom": args.basket}
    for label, basket in baskets.items():
        rows = evaluate(recipes, basket)
        print(label, json.dumps(rows))
