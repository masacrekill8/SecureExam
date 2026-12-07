(function () {
  'use strict';

  const root = document.getElementById('group-directory');
  if (!root) return;

  const auth = window.SecureExamAuth;
  const status = document.getElementById('group-status');
  const selection = document.getElementById('group-selection');
  const newButton = document.getElementById('group-new');
  const form = document.getElementById('group-form');
  const fields = document.getElementById('group-fields');
  const canManage = !fields.disabled;
  const activeLabel = document.getElementById('group-active-label');
  const active = document.getElementById('group-active');
  const membersSection = document.getElementById('group-members');
  const members = document.getElementById('group-member-list');
  const membersEmpty = document.getElementById('group-members-empty');
  const canEnroll = members.dataset.canEnroll === 'true';
  const search = document.getElementById('group-student-search');
  const results = document.getElementById('group-search-results');
  let group = null;
  let busy = false;

  async function api(path, method = 'GET', body, refreshToken = false) {
    const headers = new Headers({ Accept: 'application/json' });
    if (method !== 'GET') headers.set('X-CSRFToken', await auth.fetchCsrfToken(refreshToken));
    if (body !== undefined) headers.set('Content-Type', 'application/json');
    const response = await fetch('/api/' + path, {
      method,
      body: JSON.stringify(body),
      headers,
      credentials: 'same-origin'
    });
    if (method !== 'GET' && !refreshToken && await auth.isCsrfError(response)) {
      return api(path, method, body, true);
    }
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'No se pudo completar la solicitud.');
    return data;
  }

  async function run(action, message = '') {
    if (busy) return;
    busy = true;
    root.setAttribute('aria-busy', 'true');
    selection.disabled = true;
    fields.disabled = true;
    if (newButton) newButton.disabled = true;
    try {
      await action();
      status.textContent = message;
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
      root.removeAttribute('aria-busy');
      selection.disabled = selection.options.length <= 1;
      fields.disabled = !canManage;
      if (newButton) newButton.disabled = false;
    }
  }

  function studentRow(student, label, action) {
    const row = document.createElement('li');
    row.className = 'divider-row';
    const description = document.createElement('span');
    description.textContent = student.name + ' (' + student.email + ')';
    row.append(description);
    if (label) {
      const button = document.createElement('button');
      button.className = 'btn btn-secondary btn-sm';
      button.type = 'button';
      button.textContent = label;
      button.setAttribute('aria-label', label + ' a ' + student.name);
      button.addEventListener('click', action);
      row.append(button);
    }
    return row;
  }

  function showGroup(data) {
    group = data;
    form.reset();
    form.hidden = !group && !canManage;
    document.getElementById('group-form-title').textContent = group ? 'Datos del grupo' : 'Nuevo grupo';
    activeLabel.hidden = !group;
    membersSection.hidden = !group;
    members.replaceChildren();
    if (search) {
      search.reset();
      results.replaceChildren();
      search.hidden = !group || !group.is_active;
    }
    if (!group) return;
    form.elements.name.value = group.name;
    form.elements.code.value = group.code;
    form.elements.subject.value = group.subject || '';
    active.checked = group.is_active;
    membersEmpty.hidden = group.students.length > 0;
    for (const student of group.students) {
      members.append(studentRow(student, canEnroll ? 'Retirar' : '', () => run(async () => {
        await api('groups/' + group.id + '/students/' + student.id, 'DELETE');
        await openGroup(group.id);
      }, 'Se retiró al estudiante del grupo.')));
    }
  }

  async function openGroup(id) {
    if (id) {
      const data = await api('groups/' + id);
      showGroup(data.group);
      selection.value = id;
    } else {
      showGroup(null);
      selection.value = '';
    }
  }

  async function loadGroups(id) {
    const data = await api('groups');
    selection.replaceChildren(new Option('Selecciona un grupo', ''));
    for (const item of data.groups) {
      const label = item.code + ' — ' + item.name + (item.is_active ? '' : ' (inactivo)');
      selection.add(new Option(label, item.id));
    }
    await openGroup(id || data.groups[0]?.id);
  }

  selection.addEventListener('change', () => run(async () => {
    const id = selection.value;
    selection.value = group?.id || '';
    await openGroup(id);
  }));
  if (newButton) {
    newButton.addEventListener('click', async () => {
      await run(() => openGroup(null));
      form.elements.name.focus();
    });
  }
  if (canManage) {
    form.addEventListener('submit', event => {
      event.preventDefault();
      const payload = {
        name: form.elements.name.value,
        code: form.elements.code.value,
        subject: form.elements.subject.value
      };
      if (group) payload.is_active = active.checked;
      run(async () => {
        const result = group
          ? await api('groups/' + group.id, 'PATCH', payload)
          : await api('groups', 'POST', payload);
        await loadGroups(result.group.id);
      }, 'Grupo guardado.');
    });
  }

  if (search) {
    search.addEventListener('submit', event => {
      event.preventDefault();
      run(async () => {
        results.replaceChildren();
        const data = await api('students/search', 'POST', { q: search.elements.q.value.trim() });
        const enrolled = new Set(group.students.map(student => student.id));
        const candidates = data.students.filter(student => !enrolled.has(student.id));
        if (!candidates.length) {
          const empty = document.createElement('li');
          empty.textContent = 'No hay estudiantes disponibles para esta búsqueda.';
          results.append(empty);
        }
        for (const student of candidates) {
          results.append(studentRow(student, 'Inscribir', () => run(async () => {
            await api('groups/' + group.id + '/students', 'POST', { student_id: student.id });
            await openGroup(group.id);
          }, 'Se inscribió al estudiante en el grupo.')));
        }
      });
    });
  }

  run(() => loadGroups());
})();
