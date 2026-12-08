(() => {
  'use strict';

  const form = document.getElementById('attempt-form');
  if (!form) return;

  const status = document.getElementById('attempt-status');
  const clock = document.getElementById('attempt-clock');
  const fields = Array.from(form.querySelectorAll('fieldset[data-save-url]'));
  const button = form.querySelector('button[type=submit]');
  const csrf = form.elements.csrf_token;
  let deadline = performance.now() + Number(form.dataset.remainingMs);
  const dirty = new Map();
  let saving;
  let finishing = false;
  let expired = false;
  let retrySaveAt = 0;
  let saveFailures = 0;
  let checkingDeadline = false;
  let checkDeadlineAt = 0;

  async function send(url, method, payload, retry = true) {
    const headers = {'Accept': 'application/json', 'X-CSRFToken': csrf.value};
    if (payload !== undefined) headers['Content-Type'] = 'application/json';
    const response = await fetch(url, {
      method, headers, body: JSON.stringify(payload), credentials: 'same-origin',
      signal: AbortSignal.timeout(8000)
    });
    if (retry && await window.SecureExamAuth.isCsrfError(response)) {
      csrf.value = await window.SecureExamAuth.fetchCsrfToken(true);
      return send(url, method, payload, false);
    }
    if (response.status === 401) {
      throw new Error('Tu sesión venció. Inicia sesión en otra pestaña y vuelve a intentar aquí.');
    }
    if ([429, 502, 503, 504].includes(response.status)) {
      const error = new Error('Servicio ocupado. Tus cambios siguen pendientes en esta pestaña.');
      error.retryAfter = Math.max(0, Number(response.headers.get('Retry-After')) || 0);
      throw error;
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
    if (performance.now() < retrySaveAt) {
      return Promise.reject(new Error('Hay respuestas pendientes. Espera a que se reanude el guardado.'));
    }
    saving = (async () => {
      try {
        while (dirty.size && !expired) {
          const [url, answer] = dirty.entries().next().value;
          await send(url, 'PUT', answer);
          if (dirty.get(url) === answer) dirty.delete(url);
          saveFailures = 0;
        }
        if (!expired) status.textContent = 'Respuestas guardadas.';
      } catch (error) {
        saveFailures += 1;
        const delay = Math.max(error.retryAfter || 0, Math.min(30, 2 ** saveFailures));
        retrySaveAt = performance.now() + (delay + Math.random()) * 1000;
        throw error;
      } finally {
        saving = null;
      }
    })();
    return saving;
  }

  function retrySave() {
    if (!finishing && performance.now() >= retrySaveAt) flush().catch(error => {
      status.textContent = error instanceof TypeError || error.name === 'TimeoutError'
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
    else {
      retrySaveAt = 0;
      retrySave();
    }
  });
  setInterval(retrySave, 2000);
  button.disabled = false;

  async function tick() {
    const seconds = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
    clock.textContent = Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
    if (seconds !== 0 || expired || finishing || checkingDeadline || performance.now() < checkDeadlineAt) return;
    checkingDeadline = true;
    try {
      const response = await send(form.dataset.deadlineUrl, 'GET');
      const { remaining_ms: remaining } = await response.json();
      if (remaining > 0) {
        deadline = performance.now() + remaining;
        fields.forEach(field => { field.disabled = false; });
        status.textContent = 'Plazo actualizado. Puedes continuar.';
      } else {
        expired = true;
        fields.forEach(field => { field.disabled = true; });
        status.textContent = 'Terminó el plazo. Se entregarán las respuestas guardadas.';
        finish();
      }
    } catch (error) {
      checkDeadlineAt = performance.now() + Math.max(5, error.retryAfter || 0) * 1000;
      status.textContent = 'No se pudo confirmar el plazo. Mantén la pestaña abierta mientras se restablece la conexión.';
    } finally {
      checkingDeadline = false;
    }
  }

  tick();
  setInterval(tick, 250);
})();
