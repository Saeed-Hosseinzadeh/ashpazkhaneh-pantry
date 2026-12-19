"""Generate the GitHub Pages edition from the tested Django views."""
import os
from pathlib import Path

import django
from django.test import Client
from django.utils.html import json_script

os.environ['DJANGO_SETTINGS_MODULE'] = 'config.catalog_preview'
django.setup()

from apps.kitchen.catalog_preview import (
    DRY_ALTERNATIVES, PANTRY_LABELS, household, ingredient_guidance, load_catalog, quantity,
)


def measures(recipe, item, guests):
    label = household(recipe, item, guests)
    exact = quantity(recipe, item, guests)
    return [label or exact, exact if label else '', ingredient_guidance(recipe, item, guests)]


# Use Django's decimal rounding and vessel rules for every supported yield.
recipes = load_catalog()
for recipe in recipes:
    for item in recipe['ingredients']:
        item['short'] = PANTRY_LABELS.get(item['key'], item['name'])
        item['dry'] = DRY_ALTERNATIVES.get(item['key'])
        item['amounts'] = [measures(recipe, item, n) for n in range(1, 101)]

response = Client(HTTP_HOST='localhost').get('/')
if response.status_code != 200:
    raise RuntimeError('The preview did not render')
html = response.content.decode().replace('"/static/', '"./static/').replace('href="/"', 'href="./"')
html = html.replace('action="/#results"', 'action="./#results"')
for recipe in recipes:
    html = html.replace('/recipes/' + recipe['id'] + '/?servings=2', '#dish=' + recipe['id'])
extra = """
<dialog aria-labelledby="dish-name">
  <button type="button" class="dismiss" onclick="this.closest('dialog').close()">بستن ×</button>
  <h2 id="dish-name"></h2>
  <img class="dish-photo" alt="">
  <small>تصویر نمایشی ساخته‌شده با هوش مصنوعی</small>
  <form><label>چند نفرین؟ <input type="number" min="1" max="100" required class="guests"></label>
  <button>تنظیم مقدارها</button></form>
  <small>هر لیوان ۲۵۰ و هر قاشق چای‌خوری ۵ میلی‌لیتره.</small>
  <ul class="list"></ul>
</dialog>
<script defer src="./pantry.js"></script>
"""
html = html.replace('</head>', """<style>
dialog{width:min(94vw,570px);max-height:90dvh;border:0;border-radius:20px;padding:20px;color:#234638;background:#fffdf6}
dialog::backdrop{background:#112e26aa}
dialog .dismiss{position:sticky;top:0;float:left;padding:6px 12px}
dialog h2{margin:0 0 14px}
dialog img{max-height:230px}
dialog form{margin:14px 0}
body:has(dialog[open]){overflow:hidden}
</style></head>""")
html = html.replace('</body>', json_script(recipes,'catalog') + extra + '</body>')
html = '\n'.join(line.rstrip() for line in html.splitlines()) + '\n'
Path('index.html').write_text(html, encoding='utf-8', newline='\n')
