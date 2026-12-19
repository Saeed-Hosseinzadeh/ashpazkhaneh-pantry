"""Compare the browser ranking with the Python engine on reproducible baskets."""
import json
import random
import subprocess
from pathlib import Path

from data.dataset_pilot.pantry_probe import BASKETS, evaluate

html = Path('index.html').read_text(encoding='utf-8')
recipes = json.loads(html.split('id="catalog" type="application/json">')[1].split('</script>')[0])
keys = sorted({i['key'] for r in recipes for i in r['ingredients']} - {'water'})
rng = random.Random(42)
samples = list(BASKETS.values()) + [rng.sample(keys, rng.randrange(len(keys)+1)) for _ in range(500)]
script = """
const rank = require('./pantry.js');
const [recipes, baskets] = JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify(baskets.map(b => rank(recipes,new Set(b)).map(
  row => [row.recipe.id, row.missing.map(i => i.key).sort()]))));
"""
actual = json.loads(subprocess.check_output(['node', '-e', script],input=json.dumps([recipes,samples]).encode()))
for basket, rows in zip(samples,actual, strict=True):
    assert rows == [[r['id'],r['missing']] for r in evaluate(recipes,basket)], basket
print(f'{len(samples)} baskets match the Python rankings and shortages.')
