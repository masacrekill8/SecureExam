(() => {
  'use strict';

  const form = document.getElementById('attempt-form');
  if (!form) return;

  const status = document.getElementById('attempt-status');
  const clock = document.getElementById('attempt-clock');
  const fields = Array.from(form.querySelectorAll('fieldset[data-save-url]'));
  const button = form.querySelector('button[type=submit]');
  const csrf = form.elements.csrf_token;
  const deadline = performance.now() + Number(form.dataset.remainingMs);
  const dirty = new Map();
  let saving;
  let finishing = false;
  let expired = false;

  async function send(url, method, payload, retry = true) {
    const headers = {'Accept': 'application/json', 'X-CSRFToken': csrf.value};
    if (payload !== undefined) headers['Content-Type'] = 'application/json';
    const response = await fetch(url, {
      method, headers, body: JSON.stringify(payload), credentials: 'same-origin'
    });
    if (retry && await window.SecureExamAuth.isCsrfError(response)) {
      csrf.value = await window.SecureExamAuth.fetchCsrfToken(true);
      return send(url, method, payload, false);
    }
    if (response.status === 401) {
      throw new Error('Tu sesión venció. Inicia sesión en otra pestaña y vuelve a intentar aquí.');
    }
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.error || 'No se pudo completar la operación.');
    }
    return response;
  }

  function flush() {
    if (saving) return saving;
    if (!dirty.size || expired) return Promise.resolve();
    saving = (async () => {
      try {
        while (dirty.size && !expired) {
          const [url, answer] = dirty.entries().next().value;
          await send(url, 'PUT', answer);
          if (dirty.get(url) === answer) dirty.delete(url);
        }
        if (!expired) status.textContent = 'Respuestas guardadas.';
      } finally {
        saving = null;
      }
    })();
    return saving;
  }

  function retrySave() {
    if (!finishing) flush().catch(error => {
      status.textContent = error.message === 'Failed to fetch'
        ? 'Sin conexión. Se reintentará guardar mientras esta pestaña siga abierta.'
        : error.message;
    });
  }

  form.addEventListener('input', event => {
    const input = event.target;
    const field = input.closest('fieldset[data-save-url]');
    if (!field || expired || finishing) return;
    const answer = input.type === 'radio' ? {option_id: Number(input.value)} : {text: input.value};
    dirty.set(field.dataset.saveUrl, answer);
    status.textContent = 'Guardando respuestas…';
  });

  async function finish() {
    if (finishing) return;
    finishing = true;
    button.disabled = true;
    fields.forEach(field => { field.disabled = true; });
    try {
      if (!expired) {
        try {
          await flush();
        } catch (error) {
          if (!expired) throw error;
        }
      }
      const response = await send(form.action, 'POST');
      window.location.assign(response.url);
    } catch (error) {
      status.textContent = error.message;
      finishing = false;
      button.disabled = false;
      if (!expired) fields.forEach(field => { field.disabled = false; });
    }
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    if (expired || window.confirm('¿Entregar el examen? Después no podrás modificar las respuestas.')) finish();
  });
  window.addEventListener('online', () => {
    if (expired) finish();
    else retrySave();
  });
  setInterval(retrySave, 2000);
  button.disabled = false;

  function tick() {
    const seconds = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
    clock.textContent = Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
    if (seconds === 0 && !expired) {
      expired = true;
      fields.forEach(field => { field.disabled = true; });
      status.textContent = 'Terminó el plazo. Se entregarán las respuestas guardadas.';
      finish();
    }
  }

  tick();
  setInterval(tick, 250);
})();
