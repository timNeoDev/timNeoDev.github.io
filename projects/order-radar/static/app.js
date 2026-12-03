// Копирование в буфер обмена: data-copy="id блока" — его текст, data-copy-text="..." — готовый текст (ссылка)
document.querySelectorAll('[data-copy], [data-copy-text]').forEach(btn => {
  btn.addEventListener('click', async () => {
    const text = btn.dataset.copyText ?? document.getElementById(btn.dataset.copy).innerText;
    try {
      await navigator.clipboard.writeText(text);
      const old = btn.textContent;
      btn.textContent = '✓ Скопировано';
      setTimeout(() => { btn.textContent = old; }, 1500);
    } catch (e) {
      alert('Не удалось скопировать — выделите текст вручную');
    }
  });
});

// Автообновление: раз в 20 секунд спрашиваем сервер, не пришло ли нового; если пришло — перезагружаем страницу.
// Не мешаем, пока вы что-то печатаете или выделяете текст, — обновим, как только закончите.
if (document.body.hasAttribute('data-live')) {
  let known = null, pending = false;
  const busy = () => {
    const el = document.activeElement;
    return (el && el.matches('input, textarea, select') && el.type !== 'submit')
      || String(window.getSelection()).length > 0;
  };
  const tryReload = () => { if (pending && !document.hidden && !busy()) location.reload(); };
  const check = async () => {
    try {
      const r = await fetch('/api/pulse', {cache: 'no-store', credentials: 'same-origin'});
      if (!r.ok || !(r.headers.get('content-type') || '').includes('json')) return;
      const {v} = await r.json();
      if (known === null) known = v;
      else if (v !== known) pending = true;
      tryReload();
    } catch (e) { /* сервер перезапускается — попробуем позже */ }
  };
  check();
  setInterval(check, 20000);
  setInterval(tryReload, 3000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
}

// Ссылки на Profi.ru всегда открываем в Chrome: радар на этом же компьютере запускает его сам
document.addEventListener('click', async e => {
  const link = e.target.closest('a[href^="https://profi.ru/"], a[href^="https://www.profi.ru/"]');
  if (!link) return;
  e.preventDefault();
  try {
    const r = await fetch('/open-chrome', {method: 'POST', credentials: 'same-origin', body: new URLSearchParams({url: link.href})});
    if (r.ok) return;
  } catch (err) { /* ниже откроем обычным способом */ }
  location.href = link.href;
});

// Подтверждение удаления
document.querySelectorAll('form[data-confirm]').forEach(form => {
  form.addEventListener('submit', e => {
    if (!confirm(form.dataset.confirm)) e.preventDefault();
  });
});

// «Показать полностью» — раскрыть описание заказа в списке
document.querySelectorAll('[data-expand]').forEach(btn => {
  btn.addEventListener('click', () => {
    const desc = btn.previousElementSibling;
    const open = desc.classList.toggle('open');
    btn.textContent = open ? 'Свернуть ▴' : 'Показать полностью ▾';
  });
});
