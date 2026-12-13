/* Добавление / редактирование питомца (только администратор) */
const MAX_PHOTO = 5 * 1024 * 1024;

async function uploadPhoto(id, file) {
  const fd = new FormData(); fd.append('photo', file);
  const res = await fetch('/api/pets/' + id + '/photo', {method: 'POST', body: fd, credentials: 'same-origin'});
  const d = await res.json().catch(() => null);
  if (!res.ok) { const e = new Error((d && d.error) || 'Ошибка загрузки'); e.fields = (d && d.fields) || {}; throw e; }
  return d;
}

document.addEventListener('DOMContentLoaded', async () => {
  const u = await initPage('pet_form.html');
  if (!u) { location.href = 'login.html?next=pet_form.html'; return; }
  const root = $('#content'), id = qs('id');
  if (u.role !== 'admin') { root.innerHTML = '<div class="alert error">Доступ только для администратора.</div>'; return; }

  const form = $('#petform'), box = $('#alert'), preview = $('#preview'), photoBox = $('#photo-box');
  let editId = id;                       // после первого сохранения новой анкеты станет её id
  const species = await api('/species');
  form.elements.species_id.innerHTML = '<option value="">— выберите —</option>' + species.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('');

  function showPreview(url) {
    photoBox.hidden = !url;
    preview.style.backgroundImage = url ? `url('${url}')` : '';
  }

  if (id) {
    $('h1').textContent = 'Редактирование питомца';
    try {
      const p = await api('/pets/' + id);
      for (const k of ['name', 'species_id', 'breed', 'gender', 'age_months', 'status', 'photo_url', 'description']) form.elements[k].value = p[k];
      showPreview(p.photo_url);
    } catch (e) { alertBox(box, e.message); form.hidden = true; return; }
  }

  // предпросмотр выбранного файла
  form.elements.photo_file.addEventListener('change', () => {
    const f = form.elements.photo_file.files[0];
    if (f) showPreview(URL.createObjectURL(f));
  });

  form.addEventListener('submit', async e => {
    e.preventDefault(); alertBox(box, '');
    const file = form.elements.photo_file.files[0];
    const ok = validateForm(form, {
      name: v => v ? '' : 'Введите кличку',
      species_id: v => v ? '' : 'Выберите вид',
      gender: v => v ? '' : 'Выберите пол',
      age_months: v => /^\d+$/.test(v) && +v <= 400 ? '' : 'Целое число от 0 до 400',
      photo_url: v => !v || /^(https?:\/\/|\/uploads\/)/.test(v) ? '' : 'Ссылка должна начинаться с http(s)://',
    });
    let fileErr = '';
    if (file && !/^image\/(jpeg|png|webp|gif)$/.test(file.type)) fileErr = 'Допустимые форматы: JPG, PNG, GIF, WEBP';
    else if (file && file.size > MAX_PHOTO) fileErr = 'Файл слишком большой (максимум 5 МБ)';
    if (fileErr) { const f = $('[data-field=photo]', form); f.classList.add('invalid'); $('.err', f).textContent = fileErr; }
    if (!ok || fileErr) return;

    const body = Object.fromEntries(new FormData(form));
    delete body.photo_file; delete body.remove_photo;
    const remove = form.elements.remove_photo.checked;
    try {
      const p = await api(editId ? '/pets/' + editId : '/pets', {method: editId ? 'PUT' : 'POST', body});
      editId = p.id;
      if (file) await uploadPhoto(p.id, file);
      else if (remove) await api('/pets/' + p.id + '/photo', {method: 'DELETE'});
      location.href = 'pet.html?id=' + p.id;
    } catch (err) {
      showFieldErrors(form, err.fields);
      alertBox(box, editId && !id ? 'Анкета сохранена, но фото загрузить не удалось: ' + err.message : err.message);
    }
  });
});
