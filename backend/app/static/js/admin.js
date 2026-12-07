
/**
 * SecureExam — Módulo de Administración
 * Gestión de usuarios conectada con la API Flask.
 */
(function () {
  'use strict';

  var API = '/api/admin';

  function showToast(message) {
    if (window.SecureExamUI && typeof window.SecureExamUI.showToast === 'function') {
      window.SecureExamUI.showToast(message);
    }
  }

  function setText(id, value) {
    var element = document.getElementById(id);
    if (element) element.textContent = value;
  }

  function setError(id, message) {
    var element = document.getElementById(id);
    if (!element) return;

    element.textContent = message || '';
    element.hidden = !message;
  }

  function roleLabel(role) {
    var labels = {
      administrador: 'Administrador',
      profesor: 'Profesor',
      estudiante: 'Estudiante'
    };

    return labels[String(role || '').toLowerCase()] || role || 'Sin rol';
  }

  function formatDate(value) {
    if (!value) return 'No disponible';

    var date = new Date(value);
    if (Number.isNaN(date.getTime())) return 'No disponible';

    return new Intl.DateTimeFormat('es-MX', {
      dateStyle: 'medium',
      timeStyle: 'short'
    }).format(date);
  }

  async function apiRequest(path, options, retry) {
    options = options || {};
    retry = retry !== false;

    var headers = new Headers(options.headers || {});
    headers.set('Accept', 'application/json');
    var method = (options.method || 'GET').toUpperCase();

    if (options.body) {
      headers.set('Content-Type', 'application/json');
    }
    if (['GET', 'HEAD', 'OPTIONS'].indexOf(method) === -1) {
      if (!window.SecureExamAuth) {
        throw new Error('No está disponible el módulo de autenticación.');
      }
      var token = await window.SecureExamAuth.fetchCsrfToken(false);
      if (token) headers.set('X-CSRFToken', token);
    }

    var response = await fetch(API + path, {
      method: method,
      credentials: 'same-origin',
      headers: headers,
      body: options.body || undefined
    });

    // Renovar CSRF una sola vez si el servidor rechaza el token.
    if (retry && window.SecureExamAuth && await window.SecureExamAuth.isCsrfError(response)) {
      await window.SecureExamAuth.fetchCsrfToken(true);

      return apiRequest(path, options, false);
    }

    var data = {};
    var contentType = response.headers.get('content-type') || '';

    if (contentType.indexOf('application/json') !== -1) {
      data = await response.json();
    }

    if (!response.ok) {
      throw new Error(data.error || data.message || 'Error al comunicarse con el servidor.');
    }

    return data;
  }

  function initAdminDashboardCharts() {
    if (!window.SecureExamCharts) return;

    var activityEl = document.getElementById('admin-activity-chart');
    if (activityEl) {
      window.SecureExamCharts.renderAreaChart(
        'admin-activity-chart',
        ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'],
        [412, 538, 690, 625, 814, 340, 295],
        ' evaluaciones'
      );
    }

    var roleDistEl = document.getElementById('admin-passrate-chart');
    if (roleDistEl) {
      window.SecureExamCharts.renderBarChart(
        'admin-passrate-chart',
        ['Sistemas', 'Derecho', 'Medicina', 'Finanzas', 'Diseño'],
        [86, 79, 91, 83, 88],
        '#2563EB'
      );
    }
  }

  function initUsersTable() {
    var tbody = document.getElementById('admin-users-tbody');
    if (!tbody) return;

    var tableWrap = document.getElementById('admin-users-table-wrap');
    var emptyState = document.getElementById('admin-users-empty');
    var searchInput = document.getElementById('admin-users-search');
    var roleTabs = document.querySelectorAll('[data-user-role-filter]');
    var createForm = document.getElementById('create-user-form');
    var createDialog = document.getElementById('create-user-dialog');
    var createButton = document.getElementById('create-user-submit');
    var roleSelect = document.getElementById('new-user-role');

    var users = [];
    var currentUserId = null;
    var currentRoleFilter = 'Todos';
    var searchQuery = '';

    function filteredUsers() {
      return users.filter(function (user) {
        var matchesRole = currentRoleFilter === 'Todos' ||
          roleLabel(user.role) === currentRoleFilter;

        var query = searchQuery.toLocaleLowerCase('es-MX');
        var matchesSearch = !query ||
          String(user.name || '').toLocaleLowerCase('es-MX').includes(query) ||
          String(user.email || '').toLocaleLowerCase('es-MX').includes(query);

        return matchesRole && matchesSearch;
      });
    }

    function renderRows() {
      var filtered = filteredUsers();

      setText(
        'admin-users-count',
        filtered.length + ' de ' + users.length + ' usuarios'
      );

      tbody.replaceChildren();

      if (!filtered.length) {
        if (tableWrap) tableWrap.hidden = true;
        if (emptyState) emptyState.hidden = false;
        return;
      }

      if (tableWrap) tableWrap.hidden = false;
      if (emptyState) emptyState.hidden = true;

      filtered.forEach(function (user) {
        var tr = document.createElement('tr');

        // Nombre y correo.
        var tdUser = document.createElement('td');

        var nameDiv = document.createElement('div');
        nameDiv.style.fontWeight = '600';
        nameDiv.textContent = user.name;

        var emailDiv = document.createElement('div');
        emailDiv.style.fontSize = '0.8125rem';
        emailDiv.style.color = 'var(--text-secondary)';
        emailDiv.textContent = user.email;

        tdUser.append(nameDiv, emailDiv);

        // Rol.
        var tdRole = document.createElement('td');
        tdRole.textContent = roleLabel(user.role);

        // Fecha de creación.
        var tdCreated = document.createElement('td');
        tdCreated.className = 'font-mono';
        tdCreated.style.fontSize = '0.8125rem';
        tdCreated.textContent = formatDate(user.created_at);

        // Estado.
        var tdStatus = document.createElement('td');
        var statusSpan = document.createElement('span');
        statusSpan.className = user.is_active
          ? 'state-text state-text--success'
          : 'state-text state-text--danger';
        statusSpan.textContent = user.is_active ? '● Activo' : '▲ Suspendido';
        tdStatus.appendChild(statusSpan);

        // Acción.
        var tdActions = document.createElement('td');
        tdActions.className = 'col-numeric';

        var toggleBtn = document.createElement('button');
        toggleBtn.type = 'button';
        toggleBtn.className = 'btn btn-sm btn-secondary';
        toggleBtn.textContent = user.is_active ? 'Suspender' : 'Reactivar';
        toggleBtn.setAttribute(
          'aria-label',
          (user.is_active ? 'Suspender a ' : 'Reactivar a ') + user.name
        );

        // No permitir intentar cambiar el estado de la propia cuenta.
        if (currentUserId !== null && Number(user.id) === Number(currentUserId)) {
          toggleBtn.disabled = true;
          toggleBtn.title = 'No puedes desactivar tu propia cuenta';
        }

        toggleBtn.addEventListener('click', async function () {
          var nextState = !user.is_active;

          toggleBtn.disabled = true;
          toggleBtn.textContent = 'Guardando...';

          try {
            await apiRequest('/users/' + encodeURIComponent(user.id), {
              method: 'PATCH',
              body: JSON.stringify({ is_active: nextState })
            });

            showToast(
              user.name + (nextState ? ' fue reactivado.' : ' fue suspendido.')
            );

            await loadUsers();
          } catch (error) {
            showToast(error.message);
            toggleBtn.disabled = false;
            toggleBtn.textContent = user.is_active ? 'Suspender' : 'Reactivar';
          }
        });

        tdActions.appendChild(toggleBtn);
        tr.append(tdUser, tdRole, tdCreated, tdStatus, tdActions);
        tbody.appendChild(tr);
      });
    }

    async function loadRoles() {
      if (!roleSelect) return;

      roleSelect.replaceChildren();

      var loadingOption = document.createElement('option');
      loadingOption.value = '';
      loadingOption.textContent = 'Cargando roles...';
      roleSelect.appendChild(loadingOption);
      roleSelect.disabled = true;

      try {
        var data = await apiRequest('/roles');
        roleSelect.replaceChildren();

        var placeholder = document.createElement('option');
        placeholder.value = '';
        placeholder.textContent = 'Selecciona un rol';
        roleSelect.appendChild(placeholder);

        (data.roles || []).forEach(function (role) {
          var option = document.createElement('option');
          option.value = String(role.id);
          option.textContent = roleLabel(role.name);
          roleSelect.appendChild(option);
        });

        roleSelect.disabled = false;
      } catch (error) {
        roleSelect.replaceChildren();

        var errorOption = document.createElement('option');
        errorOption.value = '';
        errorOption.textContent = 'No se pudieron cargar los roles';
        roleSelect.appendChild(errorOption);

        roleSelect.disabled = true;
        setError('create-user-error', error.message);
      }
    }

    async function loadUsers() {
      setError('admin-users-error', '');
      setText('admin-users-count', 'Cargando usuarios...');

      try {
        var data = await apiRequest('/users');
        users = Array.isArray(data.users) ? data.users : [];
        renderRows();
      } catch (error) {
        users = [];
        tbody.replaceChildren();

        if (tableWrap) tableWrap.hidden = true;
        if (emptyState) emptyState.hidden = true;

        setText('admin-users-count', 'No se pudieron cargar los usuarios');
        setError('admin-users-error', error.message);
      }
    }

    async function loadCurrentUser() {
      try {
        var user = await window.SecureExamAuth.getCurrentUser();
        if (user && user.id !== undefined) {
          currentUserId = user.id;
        }
      } catch (error) {
        // La API administrativa seguirá protegida por el backend.
      }
    }

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        searchQuery = searchInput.value.trim();
        renderRows();
      });
    }

    roleTabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        roleTabs.forEach(function (item) {
          item.classList.remove('is-active');
        });

        tab.classList.add('is-active');
        currentRoleFilter = tab.getAttribute('data-user-role-filter') || 'Todos';
        renderRows();
      });
    });

    var resetFilterBtn = document.getElementById('admin-reset-filters-btn');

    if (resetFilterBtn) {
      resetFilterBtn.addEventListener('click', function () {
        searchQuery = '';
        currentRoleFilter = 'Todos';

        if (searchInput) searchInput.value = '';

        roleTabs.forEach(function (tab) {
          tab.classList.toggle(
            'is-active',
            tab.getAttribute('data-user-role-filter') === 'Todos'
          );
        });

        renderRows();
      });
    }

    if (createForm) {
      createForm.addEventListener('submit', async function (event) {
        event.preventDefault();

        setError('create-user-error', '');

        var name = document.getElementById('new-user-name').value.trim();
        var email = document.getElementById('new-user-email').value.trim();
        var password = document.getElementById('new-user-password').value;
        var roleId = roleSelect ? roleSelect.value : '';

        if (!name || !email || !password || !roleId) {
          setError('create-user-error', 'Completa todos los campos obligatorios.');
          return;
        }

        if (password.length < 12 || password.length > 128) {
          setError('create-user-error', 'La contraseña debe tener entre 12 y 128 caracteres.');
          return;
        }

        if (createButton) {
          createButton.disabled = true;
          createButton.textContent = 'Guardando...';
        }

        try {
          await apiRequest('/users', {
            method: 'POST',
            body: JSON.stringify({
              name: name,
              email: email,
              password: password,
              role_id: Number(roleId)
            })
          });

          createForm.reset();

          if (createDialog && createDialog.open) {
            createDialog.close();
          }

          showToast('Usuario creado correctamente.');
          await loadUsers();
        } catch (error) {
          setError('create-user-error', error.message);
        } finally {
          if (createButton) {
            createButton.disabled = false;
            createButton.textContent = 'Guardar usuario';
          }
        }
      });
    }

    // Carga inicial: identidad, roles y usuarios.
    Promise.all([
      loadCurrentUser(),
      loadRoles()
    ]).then(loadUsers);
  }

  function initSettingsForm() {
    var form = document.getElementById('admin-settings-form');
    if (!form) return;

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      showToast('Políticas de seguridad y sesión guardadas correctamente.');
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initAdminDashboardCharts();
    initUsersTable();
    initSettingsForm();
  });
})();
