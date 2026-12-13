/* Список питомцев: поиск, фильтры, пагинация */
let page = 1;

async function loadPets() {
  const form = $('#filters'), p = new URLSearchParams();
  for (const k of ['q', 'species_id', 'gender', 'status']) if (form.elements[k].value) p.set(k, form.elements[k].value);
  p.set('page', page); p.set('per_page', 6);
  const list = $('#list');
  try {
    const d = await api('/pets?' + p);
    list.innerHTML = d.items.length ? d.items.map(petCard).join('') : '<div class="empty" style="grid-column:1/-1">Никого не нашли. Попробуйте изменить фильтры.</div>';
    $('#pager').innerHTML = d.pages > 1
      ? Array.from({length: d.pages}, (_, i) => `<button class="${i + 1 === d.page ? 'cur' : ''}" data-p="${i + 1}">${i + 1}</button>`).join('') : '';
    $('#count').textContent = `Найдено: ${d.total}`;
  } catch (e) { alertBox($('#alert'), e.message); }
}

document.addEventListener('DOMContentLoaded', async () => {
  await initPage('index.html');
  const form = $('#filters');
  const species = await api('/species');
  form.elements.species_id.innerHTML += species.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('');
  form.addEventListener('submit', e => { e.preventDefault(); page = 1; loadPets(); });
  form.addEventListener('reset', () => setTimeout(() => { page = 1; loadPets(); }));
  $('#pager').addEventListener('click', e => { if (e.target.dataset.p) { page = +e.target.dataset.p; loadPets(); scrollTo({top: 0, behavior: 'smooth'}); } });
  loadPets();
});
