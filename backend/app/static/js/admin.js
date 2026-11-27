/**
 * SecureExam — Módulo de Administración (JavaScript puro)
 */
(function () {
  'use strict';

  var DEMO_USERS = [
    { id: 'USR-104', name: 'Dra. Sofía Mendoza', email: 's.mendoza@universidad.edu', role: 'Profesor', dept: 'Ciencias de la Computación', status: 'Activo', lastAccess: 'Hace 14 min' },
    { id: 'USR-108', name: 'Mtro. Carlos Rivera', email: 'c.rivera@universidad.edu', role: 'Profesor', dept: 'Matemáticas Aplicadas', status: 'Activo', lastAccess: 'Hace 2 h' },
    { id: 'USR-219', name: 'Valentina Paredes', email: 'v.paredes@alumno.edu', role: 'Estudiante', dept: 'Ingeniería en Sistemas', status: 'Activo', lastAccess: 'Hace 5 min' },
    { id: 'USR-224', name: 'Mateo Salgado', email: 'm.salgado@alumno.edu', role: 'Estudiante', dept: 'Ingeniería en Sistemas', status: 'Activo', lastAccess: 'Ayer, 19:40' },
    { id: 'USR-012', name: 'Ing. Andrés Villalobos', email: 'admin@secureexam.edu', role: 'Administrador', dept: 'Dirección Académica TI', status: 'Activo', lastAccess: 'En línea' },
    { id: 'USR-241', name: 'Lucía Fernández', email: 'l.fernandez@alumno.edu', role: 'Estudiante', dept: 'Ciberseguridad', status: 'Suspendido', lastAccess: 'Hace 9 días' }
  ];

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
    var emptyState = document.getElementById('admin-users-empty');
    var tableWrap = document.getElementById('admin-users-table-wrap');
    if (!tbody) return;

    var users = DEMO_USERS.slice();
    var currentRoleFilter = 'Todos';
    var searchQuery = '';

    var searchInput = document.getElementById('admin-users-search');
    var roleTabs = document.querySelectorAll('[data-user-role-filter]');
    var createForm = document.getElementById('create-user-form');
    var createDialog = document.getElementById('create-user-dialog');

    function renderRows() {
      var filtered = users.filter(function (u) {
        var matchesRole = currentRoleFilter === 'Todos' || u.role === currentRoleFilter;
        var q = searchQuery.toLowerCase();
        var matchesSearch = !q ||
          u.name.toLowerCase().indexOf(q) !== -1 ||
          u.email.toLowerCase().indexOf(q) !== -1 ||
          u.dept.toLowerCase().indexOf(q) !== -1;
        return matchesRole && matchesSearch;
      });

      var countEl = document.getElementById('admin-users-count');
      if (countEl) {
        countEl.textContent = filtered.length + ' usuarios mostrados';
      }

      if (!filtered.length) {
        if (tableWrap) tableWrap.hidden = true;
        if (emptyState) emptyState.hidden = false;
        return;
      }

      if (tableWrap) tableWrap.hidden = false;
      if (emptyState) emptyState.hidden = true;

      tbody.innerHTML = '';
      filtered.forEach(function (user) {
        var tr = document.createElement('tr');

        var tdUser = document.createElement('td');
        var nameDiv = document.createElement('div');
        nameDiv.style.fontWeight = '600';
        nameDiv.textContent = user.name;
        var emailDiv = document.createElement('div');
        emailDiv.style.fontSize = '0.8125rem';
        emailDiv.style.color = 'var(--text-secondary)';
        emailDiv.textContent = user.email;
        tdUser.appendChild(nameDiv);
        tdUser.appendChild(emailDiv);

        var tdRole = document.createElement('td');
        tdRole.textContent = user.role;

        var tdDept = document.createElement('td');
        tdDept.textContent = user.dept;

        var tdAccess = document.createElement('td');
        tdAccess.className = 'font-mono';
        tdAccess.style.fontSize = '0.8125rem';
        tdAccess.textContent = user.lastAccess;

        var tdStatus = document.createElement('td');
        var statusSpan = document.createElement('span');
        statusSpan.className = 'state-text ' + (user.status === 'Activo' ? 'state-text--success' : 'state-text--danger');
        statusSpan.textContent = user.status === 'Activo' ? '● Activo' : '▲ Suspendido';
        tdStatus.appendChild(statusSpan);

        var tdActions = document.createElement('td');
        tdActions.className = 'col-numeric';
        var toggleBtn = document.createElement('button');
        toggleBtn.type = 'button';
        toggleBtn.className = 'btn btn-sm btn-secondary';
        toggleBtn.textContent = user.status === 'Activo' ? 'Suspender' : 'Reactivar';
        toggleBtn.setAttribute('aria-label', (user.status === 'Activo' ? 'Suspender a ' : 'Reactivar a ') + user.name);
        toggleBtn.addEventListener('click', function () {
          user.status = user.status === 'Activo' ? 'Suspendido' : 'Activo';
          renderRows();
          if (window.SecureExamUI) {
            window.SecureExamUI.showToast('Estado actualizado para ' + user.name + ': ' + user.status);
          }
        });
        tdActions.appendChild(toggleBtn);

        tr.appendChild(tdUser);
        tr.appendChild(tdRole);
        tr.appendChild(tdDept);
        tr.appendChild(tdAccess);
        tr.appendChild(tdStatus);
        tr.appendChild(tdActions);
        tbody.appendChild(tr);
      });
    }

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        searchQuery = searchInput.value.trim();
        renderRows();
      });
    }

    roleTabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        roleTabs.forEach(function (t) { t.classList.remove('is-active'); });
        tab.classList.add('is-active');
        currentRoleFilter = tab.getAttribute('data-user-role-filter') || 'Todos';
        renderRows();
      });
    });

    if (createForm) {
      createForm.addEventListener('submit', function (event) {
        event.preventDefault();
        var nameEl = document.getElementById('new-user-name');
        var emailEl = document.getElementById('new-user-email');
        var roleEl = document.getElementById('new-user-role');
        var deptEl = document.getElementById('new-user-dept');

        var nameVal = (nameEl.value || '').trim();
        var emailVal = (emailEl.value || '').trim();
        if (!nameVal || !emailVal) return;

        users.unshift({
          id: 'USR-' + Math.floor(300 + Math.random() * 600),
          name: nameVal,
          email: emailVal,
          role: roleEl.value,
          dept: (deptEl.value || '').trim() || 'General',
          status: 'Activo',
          lastAccess: 'Recién creado'
        });

        createForm.reset();
        if (createDialog) createDialog.close();
        renderRows();
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast('Usuario agregado a la vista institucional (simulación UI).');
        }
      });
    }

    var resetFilterBtn = document.getElementById('admin-reset-filters-btn');
    if (resetFilterBtn) {
      resetFilterBtn.addEventListener('click', function () {
        searchQuery = '';
        currentRoleFilter = 'Todos';
        if (searchInput) searchInput.value = '';
        roleTabs.forEach(function (t) {
          t.classList.toggle('is-active', t.getAttribute('data-user-role-filter') === 'Todos');
        });
        renderRows();
      });
    }

    renderRows();
  }

  function initRoleMatrix() {
    var checkboxes = document.querySelectorAll('[data-role-perm]');
    if (!checkboxes.length) return;

    var counterEl = document.getElementById('active-permissions-count');
    function updateCount() {
      var checked = document.querySelectorAll('[data-role-perm]:checked').length;
      if (counterEl) {
        counterEl.textContent = checked + ' permisos habilitados en la matriz';
      }
    }

    checkboxes.forEach(function (cb) {
      cb.addEventListener('change', function () {
        updateCount();
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast('Permiso "' + cb.getAttribute('data-role-perm') + '" actualizado en vista previa.');
        }
      });
    });

    updateCount();
  }

  function initSettingsForm() {
    var form = document.getElementById('admin-settings-form');
    if (!form) return;

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (window.SecureExamUI) {
        window.SecureExamUI.showToast('Políticas de seguridad y sesión guardadas correctamente.');
      }
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initAdminDashboardCharts();
    initUsersTable();
    initRoleMatrix();
    initSettingsForm();
  });
})();
