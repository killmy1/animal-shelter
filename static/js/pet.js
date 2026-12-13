/* Карточка питомца + форма заявки на усыновление */
document.addEventListener('DOMContentLoaded', async () => {
  const u = await initPage('index.html'), id = qs('id'), root = $('#pet');
  let p;
  try { p = await api('/pets/' + id); }
  catch (e) { root.innerHTML = `<div class="empty">${e.status === 404 ? 'Питомец не найден' : esc(e.message)}. <a href="index.html">К списку</a></div>`; return; }
  document.title = p.name + ' — Приют';

  const isAdmin = u && u.role === 'admin';
  let action = '';
  if (isAdmin) {
    action = `<div class="row" style="margin-top:14px">
      <a class="btn" href="pet_form.html?id=${p.id}">Редактировать</a>
      <a class="btn secondary" href="applications.html?pet_id=${p.id}">Заявки на питомца</a>
      <button class="btn danger" id="del">Удалить</button></div>`;
  } else if (p.status !== 'available') {
    action = `<div class="alert error" style="margin-top:14px">Этот питомец уже не доступен для усыновления.</div>`;
  } else if (!u) {
    action = `<div class="alert success" style="margin-top:14px"><a href="login.html?next=${encodeURIComponent(location.pathname + location.search)}">Войдите</a> или <a href="register.html">зарегистрируйтесь</a>, чтобы подать заявку.</div>`;
  } else {
    action = `<form id="appform" class="card panel" style="margin-top:16px" novalidate>
      <h2>Заявка на усыновление</h2><div id="alert"></div>
      <div class="field" data-field="full_name"><label>ФИО</label><input name="full_name" maxlength="100"><div class="err"></div></div>
      <div class="field" data-field="phone"><label>Телефон</label><input name="phone" placeholder="+7 701 000 00 00"><div class="err"></div></div>
      <div class="field" data-field="message"><label>Расскажите о себе и условиях содержания</label><textarea name="message" rows="4" maxlength="2000"></textarea><div class="err"></div></div>
      <button class="btn">Отправить заявку</button></form>`;
  }

  root.innerHTML = `<div class="detail">
    <div class="photo" ${photoStyle(p)}>${photoInner(p)}</div>
    <div>
      <h1>${esc(p.name)} <span class="badge ${p.status}" style="vertical-align:middle">${STATUS_PET[p.status]}</span></h1>
      <dl class="kv">
        <dt>Вид</dt><dd>${esc(p.species_name)}</dd>
        <dt>Порода</dt><dd>${esc(p.breed) || '—'}</dd>
        <dt>Пол</dt><dd>${GENDER[p.gender]}</dd>
        <dt>Возраст</dt><dd>${ageText(p.age_months)}</dd>
        <dt>В приюте с</dt><dd>${fmtDate(p.created_at)}</dd>
      </dl>
      <p>${esc(p.description) || 'Описание пока не добавлено.'}</p>
      ${action}
    </div></div>`;

  const del = $('#del');
  if (del) del.onclick = async () => {
    if (!confirm(`Удалить «${p.name}» вместе со всеми заявками?`)) return;
    await api('/pets/' + p.id, {method: 'DELETE'}); location.href = 'index.html';
  };

  const form = $('#appform');
  if (form) form.addEventListener('submit', async e => {
    e.preventDefault();
    const box = $('#alert', form); alertBox(box, '');
    if (!validateForm(form, {
      full_name: v => v.length < 3 ? 'Введите ФИО (минимум 3 символа)' : '',
      phone: v => /^\+?[0-9\s\-()]{7,20}$/.test(v) ? '' : 'Введите корректный телефон',
    })) return;
    const f = form.elements;
    try {
      await api('/applications', {method: 'POST', body: {pet_id: p.id, full_name: f.full_name.value, phone: f.phone.value, message: f.message.value}});
      location.href = 'applications.html?sent=1';
    } catch (err) { showFieldErrors(form, err.fields); alertBox(box, err.message); }
  });
});
