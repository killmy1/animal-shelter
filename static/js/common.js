/* Общие функции: запросы к API, навигация, форматирование, ошибки форм */
const STATUS_PET = {available: 'Ищет дом', reserved: 'Забронирован', adopted: 'Пристроен'};
const STATUS_APP = {pending: 'На рассмотрении', approved: 'Одобрена', rejected: 'Отклонена'};
const GENDER = {male: 'Мальчик', female: 'Девочка'};
const EMOJI = {'Собака': '🐶', 'Кошка': '🐱', 'Кролик': '🐰', 'Птица': '🦜', 'Грызун': '🐹', 'Рыба': '🐟'};

async function api(path, {method = 'GET', body} = {}) {
  const res = await fetch('/api' + path, {
    method, credentials: 'same-origin',
    headers: body ? {'Content-Type': 'application/json'} : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch (e) { /* пустой ответ */ }
  if (!res.ok) {
    const err = new Error((data && data.error) || 'Ошибка запроса');
    err.status = res.status; err.fields = (data && data.fields) || {};
    throw err;
  }
  return data;
}

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const qs = name => new URLSearchParams(location.search).get(name);
const $ = (sel, root = document) => root.querySelector(sel);

function ageText(m) {
  if (m < 12) return m + ' мес.';
  const y = Math.floor(m / 12), r = m % 12;
  const word = (y % 10 === 1 && y % 100 !== 11) ? 'год' : ([2, 3, 4].includes(y % 10) && ![12, 13, 14].includes(y % 100)) ? 'года' : 'лет';
  return y + ' ' + word + (r ? ' ' + r + ' мес.' : '');
}
const fmtDate = iso => new Date(iso).toLocaleDateString('ru-RU', {day: '2-digit', month: '2-digit', year: 'numeric'});

function photoStyle(p) { return p.photo_url ? `style="background-image:url('${esc(p.photo_url)}')"` : ''; }
function photoInner(p) { return p.photo_url ? '' : (EMOJI[p.species_name] || '🐾'); }

function alertBox(container, msg, type = 'error') {
  container.innerHTML = msg ? `<div class="alert ${type}">${esc(msg)}</div>` : '';
}

/* Подсветка ошибок валидации под полями: поля помечены data-field="имя" */
function showFieldErrors(form, fields = {}) {
  form.querySelectorAll('.field').forEach(f => {
    const name = f.dataset.field, msg = fields[name];
    f.classList.toggle('invalid', !!msg);
    const e = $('.err', f); if (e) e.textContent = msg || '';
  });
}

/* Клиентская проверка обязательных и простых правил до отправки */
function validateForm(form, rules) {
  const errs = {};
  for (const [name, check] of Object.entries(rules)) {
    const el = form.elements[name];
    const msg = check(el ? el.value.trim() : '');
    if (msg) errs[name] = msg;
  }
  showFieldErrors(form, errs);
  return Object.keys(errs).length === 0;
}

let currentUser = null;

async function initPage(active) {
  try { currentUser = await api('/auth/me'); } catch (e) { currentUser = null; }
  const u = currentUser;
  const links = [['index.html', 'Питомцы']];
  if (u) links.push(['applications.html', u.role === 'admin' ? 'Все заявки' : 'Мои заявки']);
  if (u && u.role === 'admin') links.push(['pet_form.html', 'Добавить питомца']);
  links.push(['docs.html', 'API']);
  $('header.site').innerHTML = `
    <div class="bar">
      <a class="brand" href="index.html">🐾 Приют «Добрые лапы»</a>
      <nav>${links.map(([h, t]) => `<a href="${h}" class="${h === active ? 'active' : ''}">${t}</a>`).join('')}</nav>
      <div class="userbox">${u
        ? `<span>${esc(u.username)} · ${u.role === 'admin' ? 'администратор' : 'пользователь'}</span><button class="btn secondary small" id="logout">Выйти</button>`
        : `<a class="btn secondary small" href="login.html">Войти</a><a class="btn small" href="register.html">Регистрация</a>`}
      </div>
    </div>`;
  const lo = $('#logout');
  if (lo) lo.onclick = async () => { await api('/auth/logout', {method: 'POST'}); location.href = 'index.html'; };
  return u;
}

function petCard(p) {
  return `<a class="card pet" href="pet.html?id=${p.id}" style="color:inherit;text-decoration:none">
    <div class="photo" ${photoStyle(p)}>${photoInner(p)}</div>
    <div class="body">
      <h3>${esc(p.name)}</h3>
      <div class="meta">${esc(p.species_name)}${p.breed ? ' · ' + esc(p.breed) : ''}</div>
      <div class="meta">${GENDER[p.gender]} · ${ageText(p.age_months)}</div>
      <span class="badge ${p.status}">${STATUS_PET[p.status]}</span>
    </div></a>`;
}
