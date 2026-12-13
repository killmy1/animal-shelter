/* Заявки: пользователь видит свои, администратор — все и меняет статусы */
async function load(u) {
  const p = new URLSearchParams();
  if ($('#fstatus').value) p.set('status', $('#fstatus').value);
  if (qs('pet_id')) p.set('pet_id', qs('pet_id'));
  const list = $('#list');
  const items = await api('/applications?' + p);
  if (!items.length) { list.innerHTML = '<div class="empty">Заявок пока нет.</div>'; return; }
  const admin = u.role === 'admin';
  list.innerHTML = items.map(a => `
    <div class="card app" data-id="${a.id}">
      <div class="app-head">
        <div><strong><a href="pet.html?id=${a.pet_id}">${esc(a.pet_name)}</a></strong>
          <span class="small"> · заявка №${a.id} от ${fmtDate(a.created_at)}${admin ? ' · ' + esc(a.username) : ''}</span></div>
        <span class="badge ${a.status}">${STATUS_APP[a.status]}</span>
      </div>
      <div class="small" style="margin-top:6px">${esc(a.full_name)} · ${esc(a.phone)}</div>
      ${a.message ? `<blockquote>${esc(a.message)}</blockquote>` : ''}
      ${a.admin_comment && !admin ? `<div class="small"><b>Комментарий приюта:</b> ${esc(a.admin_comment)}</div>` : ''}
      ${admin ? `<div class="admin-tools">
          <div><label>Статус</label><select class="st">${Object.entries(STATUS_APP).map(([k, v]) => `<option value="${k}" ${k === a.status ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label>Комментарий</label><input class="cm" value="${esc(a.admin_comment)}" maxlength="1000"></div>
          <div class="row"><button class="btn small save">Сохранить</button><button class="btn danger small rm">Удалить</button></div>
        </div>`
        : (a.status === 'pending' ? `<div class="row" style="margin-top:8px"><button class="btn danger small rm">Отменить заявку</button></div>` : '')}
    </div>`).join('');
}

document.addEventListener('DOMContentLoaded', async () => {
  const u = await initPage('applications.html');
  if (!u) { location.href = 'login.html?next=applications.html'; return; }
  $('h1').textContent = u.role === 'admin' ? 'Все заявки на усыновление' : 'Мои заявки';
  if (qs('sent')) alertBox($('#alert'), 'Заявка отправлена! Приют свяжется с вами после рассмотрения.', 'success');
  $('#fstatus').addEventListener('change', () => load(u));

  $('#list').addEventListener('click', async e => {
    const card = e.target.closest('.app'); if (!card) return;
    const id = card.dataset.id;
    try {
      if (e.target.classList.contains('save')) {
        await api('/applications/' + id, {method: 'PUT', body: {status: $('.st', card).value, admin_comment: $('.cm', card).value}});
        alertBox($('#alert'), 'Заявка обновлена', 'success'); load(u);
      } else if (e.target.classList.contains('rm')) {
        if (!confirm('Удалить заявку?')) return;
        await api('/applications/' + id, {method: 'DELETE'}); load(u);
      }
    } catch (err) { alertBox($('#alert'), err.message); }
  });
  load(u);
});
