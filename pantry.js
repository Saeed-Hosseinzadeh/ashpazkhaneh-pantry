// Keep pantry selections in the URL fragment so the host never receives them.
function rank(recipes, selected) {
  const results = [];
  for (const recipe of recipes) {
    const required = recipe.ingredients.filter(i => !i.optional && i.key !== 'water');
    const missing = required.filter(i => !selected.has(i.key));
    const hits = required.filter(i => selected.has(i.key) && !['oil', 'salt'].includes(i.key));
    if (!hits.length || missing.length > 2) continue;
    if (missing.length === 2 && hits.every(i => i.key === 'onion')) continue;
    results.push({recipe, missing, score: (required.length - missing.length) / required.length});
  }
  return results.sort((a,b) => b.score - a.score || a.missing.length - b.missing.length ||
    a.recipe.id.localeCompare(b.recipe.id));
}

function start() {
  const recipes = JSON.parse(document.querySelector('#catalog').textContent);
  const form = document.querySelector('#pantry form');
  const results = document.querySelector('#results');
  const grid = results.querySelector('.grid');
  const cards = new Map([...grid.children].map(card => [card.dataset.recipeId, card]));
  const inputs = [...form.querySelectorAll('input[type=checkbox]')];
  const dialog = document.querySelector('dialog');
  const count = form.elements.servings;
  const fa = n => Number(n).toLocaleString('fa-IR');

  function element(tag, text, cls) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }

  function render() {
    const params = new URLSearchParams(location.hash.slice(1));
    const guests = Number(params.get('servings'));
    const n = Number.isInteger(guests) && guests >= 1 && guests <= 100 ? guests : 2;
    count.value = n;
    const selected = new Set(params.getAll('ingredient'));
    const searched = params.has('search');
    for (const input of inputs) input.checked = selected.has(input.value);
    form.querySelector('.ingredients').dispatchEvent(new Event('change'));
    params.delete('dish');
    const rows = searched ? rank(recipes, selected) : recipes.map(recipe => ({recipe, missing: []}));
    results.replaceChildren();
    for (const partial of [false, true]) {
      const group = rows.filter(row => Boolean(row.missing.length) === partial);
      if (!group.length) continue;
      const title = !searched ? 'همهٔ غذاها' : partial ? 'با یکی دو قلم دیگه' : 'بدون خرید';
      const container = grid.cloneNode(false);
      results.append(element('h2', title + ' (' + fa(group.length) + ')'), container);
      for (const {recipe, missing} of group) {
        const card = cards.get(recipe.id);
        const link = new URLSearchParams(params);
        link.set('dish', recipe.id);
        for (const a of card.querySelectorAll('a')) a.href = '#' + link;
        card.querySelector('.shortages')?.remove();
        if (missing.length) {
          const box = element('div', 'برای ' + fa(n) + ' نفر لازم داری', 'shortages');
          for (const item of missing) {
            box.append(element('p', item.short + ' · ' + item.amounts[n-1][0]));
            if (selected.has(item.dry)) box.append(element('small','اول بپز و آبکش کن. زمانش جداست.'));
          }
          card.querySelector('.read-recipe').before(box);
        }
        container.append(card);
      }
    }
    if (!rows.length) results.append(element('h2','یه مادهٔ اصلی دیگه اضافه کن تا غذاهای بیشتری پیدا کنیم.'));
    const id = new URLSearchParams(location.hash.slice(1)).get('dish');
    const dish = recipes.find(r => r.id === id);
    if (!dish) {
      dialog.close();
      if (searched) results.scrollIntoView();
      return;
    }
    dialog.querySelector('h2').textContent = dish.name;
    const photo = dialog.querySelector('img');
    photo.src = 'static/kitchen/' + dish.id.toLowerCase() + '.jpg';
    photo.alt = dish.name;
    dialog.querySelector('input').value = n;
    const list = dialog.querySelector('ul');
    list.replaceChildren();
    for (const i of dish.ingredients) {
      const status = i.optional ? 'اختیاری' : i.key === 'water' ? 'آب' : !searched ? 'ضروری' :
        selected.has(i.key) ? 'موجود' : selected.has(i.dry) ? 'اول بپز و آبکش کن' : 'کمبود';
      const [measure, reference, note] = i.amounts[n-1];
      const li = element('li', i.name + ' · ' + status);
      li.append(element('div',measure,'ingredient-amount'), element('small',[reference,note].filter(Boolean).join(' · ')));
      list.append(li);
    }
    if (!dialog.open) { dialog.showModal(); dialog.scrollTop = 0; }
  }

  form.onsubmit = event => {
    event.preventDefault();
    location.hash = new URLSearchParams(new FormData(form)).toString();
    results.scrollIntoView();
  };
  dialog.querySelector('form').onsubmit = event => {
    event.preventDefault();
    const params = new URLSearchParams(location.hash.slice(1));
    params.set('servings',dialog.querySelector('input').value);
    location.replace('#' + params);
  };
  dialog.onclose = () => {
    const params = new URLSearchParams(location.hash.slice(1));
    if (!params.has('dish')) return;
    params.delete('dish');
    location.replace('#' + params);
  };
  document.querySelector('.basket-jump').onclick = event => {
    event.preventDefault();
    form.scrollIntoView();
    count.focus({preventScroll:true});
  };
  window.addEventListener('hashchange', render);
  render();
}

if (typeof document !== 'undefined') start();
if (typeof module !== 'undefined') module.exports = rank;
