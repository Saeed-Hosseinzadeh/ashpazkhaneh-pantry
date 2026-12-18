(() => {
  const search = document.getElementById('ingredient-search');
  const list = document.querySelector('.ingredients');
  if (!search || !list) return;

  const empty = document.getElementById('ingredient-empty');
  const counter = document.getElementById('selection-count');

  // Persian keyboards differ in letter forms and the use of half-spaces.
  function normalize(value) {
    return value.replace(/ي/g, 'ی').replace(/ك/g, 'ک').replace(/[\s\u200c]+/g, '').toLowerCase();
  }

  const entries = Array.from(list.querySelectorAll('label'), label => ({
    label,
    name: normalize(label.textContent),
    alias: normalize(label.dataset.aliases || ''),
  }));

  function filterIngredients() {
    const query = normalize(search.value);
    let visible = 0;
    for (const {label, name, alias} of entries) {
      // Hide the label only. Disabling filtered checkboxes would drop pantry
      // selections from the submitted form.
      label.hidden = !name.includes(query) && !alias.includes(query);
      if (!label.hidden) visible++;
    }
    empty.hidden = visible > 0;
  }

  function updateCount() {
    const count = list.querySelectorAll('input:checked').length;
    counter.textContent = count
      ? `${count.toLocaleString('fa-IR')} ماده انتخاب کردی`
      : 'مواد موجود در یخچال و کابینت را انتخاب کن.';
  }

  search.addEventListener('input', filterIngredients);
  list.addEventListener('change', updateCount);
  filterIngredients();
  updateCount();
})();
