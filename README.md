# Ashpazkhaneh | Pantry to plate

A Persian, right-to-left Django app that turns a basket of ingredients into a shortlist of meals and a serving-adjusted shopping list.

![Chive kuku](static/kitchen/irp-02-card.jpg)

**[Launch the interactive demo](https://saeed-hosseinzadeh.github.io/ashpazkhaneh-pantry/)** · [Try a sample basket](https://saeed-hosseinzadeh.github.io/ashpazkhaneh-pantry/#search=1&servings=2&ingredient=rice&ingredient=onion&ingredient=oil)

## Browser edition

The live demo runs entirely in the browser on GitHub Pages. Choose ingredients, select a dish and adjust servings. The URL fragment keeps the basket shareable. Anyone with the full link can see that selection.

Django renders the initial page and calculates household measures for 1–100 servings at build time. JavaScript ranks dishes locally. After changes, run `python build_pages.py` and `python test_pages.py` from the repository root with Django and Node.js installed. Commit the regenerated page with its source. The parity check compares rankings and shortages across 506 synthetic baskets.

## Try it locally

Use Python 3.14 in a fresh virtual environment. Run these commands from the repository root.

~~~sh
python -m pip install -r requirements.txt
python manage.py test config.test_catalog_preview
python manage.py runserver 127.0.0.1:18014 --insecure --noreload
~~~

Open [the pilot](http://127.0.0.1:18014/) or [try rice, onion and oil for two](http://127.0.0.1:18014/?ingredient=rice&ingredient=onion&ingredient=oil&servings=2#results). Expect three rice dishes. Open the tomato rice card, change the serving count and return to see the updated quantities. Keep the development server on loopback. The static file flag is for local demonstrations only.

## Engineering highlights

- [Pantry ranking](data/dataset_pilot/pantry_probe.py) scores essential ingredient coverage with deterministic tie breaks. Dry legumes require preparation. Optional ingredients never lower the score.
- [Django views](apps/kitchen/catalog_preview.py) check file integrity and validate query parameters. Basket state travels in the URL. No database, credentials or account setup is required.
- [Serving estimates](apps/kitchen/preview_measures.py) pair decimal quantities with household units. Pan-dependent oil stays tied to the original batch.
- [HTTP tests](config/test_catalog_preview.py) cover ranking, quantities, image mapping, navigation and invalid requests.

## Scope

This standalone portfolio edition demonstrates discovery and shopping with ten sample ingredient lists. The complete application's PostgreSQL publication workflow, editorial drafts and operational tooling remain private. Matching checks presence only. Quantities are estimates and the AI-generated illustrations do not document cooking trials.
