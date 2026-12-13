/* Вход и регистрация */
document.addEventListener('DOMContentLoaded', async () => {
  const u = await initPage(null);
  if (u) { location.href = 'index.html'; return; }
  const form = $('form'), box = $('#alert'), isReg = form.dataset.mode === 'register';

  form.addEventListener('submit', async e => {
    e.preventDefault(); alertBox(box, '');
    const rules = isReg ? {
      username: v => v.length < 3 || v.length > 30 ? 'Логин: от 3 до 30 символов' : '',
      email: v => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v) ? '' : 'Введите корректный email',
      password: v => v.length < 6 ? 'Пароль: минимум 6 символов' : '',
      password2: v => !v ? 'Повторите пароль' : v !== form.elements.password.value ? 'Пароли не совпадают' : '',
    } : {
      login: v => v ? '' : 'Введите логин или email',
      password: v => v ? '' : 'Введите пароль',
    };
    if (!validateForm(form, rules)) return;
    const f = form.elements;
    try {
      await api(isReg ? '/auth/register' : '/auth/login', {method: 'POST', body: isReg
        ? {username: f.username.value, email: f.email.value, password: f.password.value}
        : {login: f.login.value, password: f.password.value}});
      location.href = qs('next') || 'index.html';
    } catch (err) {
      showFieldErrors(form, err.fields);
      alertBox(box, err.message);
    }
  });
});
