/**
 * SecureExam — Módulo Docente / Profesor (JavaScript puro)
 */
(function () {
  'use strict';

  var DEMO_QUESTIONS = [
    { id: 'PREG-01', topic: 'Redes y Protocolos', type: 'Opción múltiple', difficulty: 'Media', points: 2, stem: '¿Qué encabezado HTTP protege contra ataques CSRF en sesiones de Flask?' },
    { id: 'PREG-02', topic: 'Bases de Datos', type: 'Opción múltiple', difficulty: 'Alta', points: 3, stem: 'En PostgreSQL, ¿qué nivel de aislamiento previene lecturas fantasma?' },
    { id: 'PREG-03', topic: 'Ciberseguridad', type: 'Verdadero / Falso', difficulty: 'Básica', points: 1, stem: 'Almacenar tokens CSRF en localStorage expone la sesión a vulnerabilidades XSS.' },
    { id: 'PREG-04', topic: 'Arquitectura Web', type: 'Respuesta abierta', difficulty: 'Alta', points: 4, stem: 'Explica el ciclo completo de autenticación mediante cookies HttpOnly y verificación de sesión.' },
    { id: 'PREG-05', topic: 'Estructuras de Datos', type: 'Opción múltiple', difficulty: 'Media', points: 2, stem: '¿Cuál es la complejidad temporal promedio de búsqueda en una tabla hash bien dimensionada?' }
  ];

  function initFacultyCharts() {
    if (!window.SecureExamCharts) return;
    var distEl = document.getElementById('profesor-distribution-chart');
    if (distEl) {
      window.SecureExamCharts.renderBarChart(
        'profesor-distribution-chart',
        ['0-59', '60-69', '70-79', '80-89', '90-100'],
        [4, 9, 18, 29, 22],
        '#2563EB'
      );
    }
  }

  function initQuestionBank() {
    var tbody = document.getElementById('question-bank-tbody');
    var emptyBox = document.getElementById('question-bank-empty');
    var tableWrap = document.getElementById('question-bank-table-wrap');
    if (!tbody) return;

    var questions = DEMO_QUESTIONS.slice();
    var activeDifficulty = 'Todas';
    var searchTerm = '';

    var searchInput = document.getElementById('qb-search-input');
    var diffTabs = document.querySelectorAll('[data-qb-difficulty]');
    var form = document.getElementById('create-question-form');
    var dialog = document.getElementById('create-question-dialog');

    function renderQuestions() {
      var filtered = questions.filter(function (q) {
        var matchesDiff = activeDifficulty === 'Todas' || q.difficulty === activeDifficulty;
        var s = searchTerm.toLowerCase();
        var matchesText = !s ||
          q.stem.toLowerCase().indexOf(s) !== -1 ||
          q.topic.toLowerCase().indexOf(s) !== -1;
        return matchesDiff && matchesText;
      });

      var countEl = document.getElementById('qb-count-label');
      if (countEl) countEl.textContent = filtered.length + ' reactivos disponibles';

      if (!filtered.length) {
        if (tableWrap) tableWrap.hidden = true;
        if (emptyBox) emptyBox.hidden = false;
        return;
      }

      if (tableWrap) tableWrap.hidden = false;
      if (emptyBox) emptyBox.hidden = true;

      tbody.innerHTML = '';
      filtered.forEach(function (item) {
        var tr = document.createElement('tr');

        var tdStem = document.createElement('td');
        var stemTitle = document.createElement('div');
        stemTitle.style.fontWeight = '600';
        stemTitle.textContent = item.stem;
        var metaLine = document.createElement('div');
        metaLine.className = 'meta-line';
        metaLine.style.marginTop = '4px';
        metaLine.innerHTML = '<span>' + item.id + '</span><span class="meta-sep">·</span><span>' + item.topic + '</span>';
        tdStem.appendChild(stemTitle);
        tdStem.appendChild(metaLine);

        var tdType = document.createElement('td');
        tdType.textContent = item.type;

        var tdDiff = document.createElement('td');
        var diffClass = item.difficulty === 'Alta' ? 'state-text--violet' :
                        item.difficulty === 'Media' ? 'state-text--info' : 'state-text--success';
        tdDiff.innerHTML = '<span class="state-text ' + diffClass + '">' + item.difficulty + '</span>';

        var tdPts = document.createElement('td');
        tdPts.className = 'col-numeric font-mono';
        tdPts.textContent = item.points + ' pts';

        var tdAct = document.createElement('td');
        tdAct.className = 'col-numeric';
        var removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'btn btn-sm btn-ghost';
        removeBtn.textContent = 'Archivar';
        removeBtn.setAttribute('aria-label', 'Archivar pregunta ' + item.id);
        removeBtn.addEventListener('click', function () {
          questions = questions.filter(function (q) { return q.id !== item.id; });
          renderQuestions();
          if (window.SecureExamUI) window.SecureExamUI.showToast('Reactivo ' + item.id + ' archivado.');
        });
        tdAct.appendChild(removeBtn);

        tr.appendChild(tdStem);
        tr.appendChild(tdType);
        tr.appendChild(tdDiff);
        tr.appendChild(tdPts);
        tr.appendChild(tdAct);
        tbody.appendChild(tr);
      });
    }

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        searchTerm = searchInput.value.trim();
        renderQuestions();
      });
    }

    diffTabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        diffTabs.forEach(function (t) { t.classList.remove('is-active'); });
        tab.classList.add('is-active');
        activeDifficulty = tab.getAttribute('data-qb-difficulty') || 'Todas';
        renderQuestions();
      });
    });

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var stemVal = (document.getElementById('new-q-stem').value || '').trim();
        var topicVal = (document.getElementById('new-q-topic').value || '').trim();
        var typeVal = document.getElementById('new-q-type').value;
        var diffVal = document.getElementById('new-q-difficulty').value;
        var ptsVal = parseInt(document.getElementById('new-q-points').value, 10) || 2;
        if (!stemVal) return;

        questions.unshift({
          id: 'PREG-' + String(questions.length + 10).padStart(2, '0'),
          stem: stemVal,
          topic: topicVal || 'General',
          type: typeVal,
          difficulty: diffVal,
          points: ptsVal
        });

        form.reset();
        if (dialog) dialog.close();
        renderQuestions();
        if (window.SecureExamUI) window.SecureExamUI.showToast('Pregunta agregada al banco docente.');
      });
    }

    var resetBtn = document.getElementById('qb-reset-btn');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        searchTerm = '';
        activeDifficulty = 'Todas';
        if (searchInput) searchInput.value = '';
        diffTabs.forEach(function (t) {
          t.classList.toggle('is-active', t.getAttribute('data-qb-difficulty') === 'Todas');
        });
        renderQuestions();
      });
    }

    renderQuestions();
  }

  function escapeText(value) {
    var div = document.createElement('div');
    div.textContent = value == null ? '' : String(value);
    return div.innerHTML;
  }

  async function fetchProfesorAssignments() {
    var response = await fetch('/api/profesor/asignaciones', {
      method: 'GET',
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' }
    });
    if (!response.ok) {
      throw new Error('No se pudieron cargar los alumnos y exámenes.');
    }
    return response.json();
  }

  async function postWithCsrf(url, payload) {
    var token = window.SecureExamAuth
      ? await window.SecureExamAuth.fetchCsrfToken(false)
      : '';
    var response = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-CSRFToken': token
      },
      body: JSON.stringify(payload)
    });
    if (window.SecureExamAuth && await window.SecureExamAuth.isCsrfError(response)) {
      token = await window.SecureExamAuth.fetchCsrfToken(true);
      response = await fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
          'X-CSRFToken': token
        },
        body: JSON.stringify(payload)
      });
    }
    var data = {};
    try {
      data = await response.json();
    } catch (_err) {
      data = {};
    }
    if (!response.ok) {
      throw new Error(data.error || 'No se pudo guardar la asignación.');
    }
    return data;
  }

  function initExamBuilder() {
    var listEl = document.getElementById('builder-questions-list');
    var form = document.getElementById('exam-builder-form');
    if (!listEl || !form) return;

    var selectedQuestions = DEMO_QUESTIONS.slice(0, 3);
    var allStudents = [];
    var selectedStudentIds = new Set();
    var studentSearchTerm = '';

    var checklistEl = document.getElementById('builder-students-checklist');
    var studentSearchEl = document.getElementById('builder-student-search');
    var syncGroupBtn = document.getElementById('builder-sync-group-btn');
    var groupSelectEl = document.getElementById('exam-group-select');
    var studentTotalEl = document.getElementById('builder-total-students');

    function getSelectedGroupShortName() {
      var raw = groupSelectEl ? groupSelectEl.value : 'Grupo 4B';
      return raw.split('—')[0].trim();
    }

    function renderStudentChecklist() {
      if (!checklistEl) return;
      if (studentTotalEl) studentTotalEl.textContent = String(selectedStudentIds.size);

      var q = studentSearchTerm.toLowerCase();
      var visible = allStudents.filter(function (s) {
        if (!q) return true;
        return (
          s.name.toLowerCase().indexOf(q) !== -1 ||
          s.matricula.toLowerCase().indexOf(q) !== -1 ||
          s.group.toLowerCase().indexOf(q) !== -1
        );
      });

      checklistEl.innerHTML = '';
      if (!visible.length) {
        var empty = document.createElement('div');
        empty.className = 'form-hint';
        empty.textContent = 'Sin coincidencias para esa búsqueda.';
        checklistEl.appendChild(empty);
        return;
      }

      visible.forEach(function (student) {
        var row = document.createElement('label');
        row.className = 'divider-row';
        row.style.cursor = 'pointer';

        var left = document.createElement('div');
        left.style.display = 'flex';
        left.style.alignItems = 'center';
        left.style.gap = '10px';

        var cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.checked = selectedStudentIds.has(student.id);
        cb.style.width = '18px';
        cb.style.height = '18px';
        cb.style.accentColor = 'var(--blue-600)';
        cb.setAttribute('aria-label', 'Autorizar a ' + student.name);
        cb.addEventListener('change', function () {
          if (cb.checked) selectedStudentIds.add(student.id);
          else selectedStudentIds.delete(student.id);
          if (studentTotalEl) studentTotalEl.textContent = String(selectedStudentIds.size);
        });

        var info = document.createElement('div');
        info.innerHTML =
          '<div style="font-weight:600;">' + escapeText(student.name) + '</div>' +
          '<div class="meta-line"><span class="font-mono">' + escapeText(student.matricula) + '</span><span class="meta-sep">·</span><span>' + escapeText(student.group) + '</span></div>';

        left.appendChild(cb);
        left.appendChild(info);
        row.appendChild(left);
        checklistEl.appendChild(row);
      });
    }

    function selectStudentsByCurrentGroup() {
      var targetGroup = getSelectedGroupShortName();
      selectedStudentIds = new Set();
      allStudents.forEach(function (s) {
        if (s.group === targetGroup) selectedStudentIds.add(s.id);
      });
      renderStudentChecklist();
    }

    if (studentSearchEl) {
      studentSearchEl.addEventListener('input', function () {
        studentSearchTerm = studentSearchEl.value.trim();
        renderStudentChecklist();
      });
    }

    if (syncGroupBtn) {
      syncGroupBtn.addEventListener('click', function () {
        selectStudentsByCurrentGroup();
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast('Alumnos de ' + getSelectedGroupShortName() + ' seleccionados.');
        }
      });
    }

    fetchProfesorAssignments()
      .then(function (data) {
        allStudents = data.students || [];
        selectStudentsByCurrentGroup();
      })
      .catch(function () {
        allStudents = [];
      });

    function renderSelected() {
      listEl.innerHTML = '';
      var totalPoints = 0;

      selectedQuestions.forEach(function (q, index) {
        totalPoints += q.points;
        var row = document.createElement('div');
        row.className = 'divider-row';

        var left = document.createElement('div');
        var title = document.createElement('div');
        title.style.fontWeight = '600';
        title.textContent = (index + 1) + '. ' + q.stem;
        var sub = document.createElement('div');
        sub.className = 'meta-line';
        sub.style.marginTop = '4px';
        sub.innerHTML = '<span>' + q.type + '</span><span class="meta-sep">·</span><span>' + q.difficulty + '</span><span class="meta-sep">·</span><span class="font-mono">' + q.points + ' pts</span>';
        left.appendChild(title);
        left.appendChild(sub);

        var rmBtn = document.createElement('button');
        rmBtn.type = 'button';
        rmBtn.className = 'btn btn-sm btn-ghost';
        rmBtn.textContent = 'Quitar';
        rmBtn.addEventListener('click', function () {
          selectedQuestions = selectedQuestions.filter(function (item) { return item.id !== q.id; });
          renderSelected();
        });

        row.appendChild(left);
        row.appendChild(rmBtn);
        listEl.appendChild(row);
      });

      var summaryCount = document.getElementById('builder-total-questions');
      var summaryPts = document.getElementById('builder-total-points');
      if (summaryCount) summaryCount.textContent = String(selectedQuestions.length);
      if (summaryPts) summaryPts.textContent = totalPoints + ' pts';
    }

    var addQuestionBtn = document.getElementById('builder-add-sample-btn');
    if (addQuestionBtn) {
      addQuestionBtn.addEventListener('click', function () {
        var next = DEMO_QUESTIONS.find(function (cand) {
          return !selectedQuestions.some(function (s) { return s.id === cand.id; });
        });
        if (next) {
          selectedQuestions.push(next);
          renderSelected();
          if (window.SecureExamUI) window.SecureExamUI.showToast('Reactivo añadido desde el banco.');
        } else if (window.SecureExamUI) {
          window.SecureExamUI.showToast('Todos los reactivos de muestra ya están en el examen.');
        }
      });
    }

    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      var titleVal = (document.getElementById('exam-title-input').value || '').trim();
      if (!titleVal) {
        if (window.SecureExamUI) window.SecureExamUI.showToast('Indica un título para el examen.');
        return;
      }

      var durationVal = parseInt(document.getElementById('exam-duration-input').value, 10) || 45;
      var groupVal = groupSelectEl ? groupSelectEl.value : 'Grupo 4B';
      var ids = Array.from(selectedStudentIds);

      try {
        await postWithCsrf('/api/profesor/examenes', {
          title: titleVal,
          group: groupVal,
          durationMinutes: durationVal,
          questionCount: selectedQuestions.length || 3,
          studentIds: ids
        });
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast(
            'Examen "' + titleVal + '" publicado para ' + ids.length + ' alumno(s).'
          );
        }
      } catch (err) {
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast(err.message || 'Error al publicar el examen.');
        }
      }
    });

    renderSelected();
  }

  function initGradingReview() {
    var scoreInputs = document.querySelectorAll('[data-rubric-score]');
    var totalEl = document.getElementById('grading-total-score');
    var saveBtn = document.getElementById('save-grading-btn');
    if (!scoreInputs.length || !totalEl) return;

    function recalc() {
      var autoBase = 68;
      var openSum = 0;
      scoreInputs.forEach(function (inp) {
        var val = Math.max(0, Math.min(parseFloat(inp.max) || 16, parseFloat(inp.value) || 0));
        openSum += val;
      });
      totalEl.textContent = (autoBase + openSum).toFixed(0) + ' / 100';
    }

    scoreInputs.forEach(function (inp) {
      inp.addEventListener('input', recalc);
    });

    if (saveBtn) {
      saveBtn.addEventListener('click', function () {
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast('Calificación y retroalimentación guardadas para el estudiante.');
        }
      });
    }

    recalc();
  }

  function initGroupsAssign() {
    var examTargetSelect = document.getElementById('assign-exam-target');
    var tbody = document.getElementById('student-assign-tbody');
    var assignForm = document.getElementById('assign-exam-form');
    var assignDialog = document.getElementById('assign-exam-dialog');
    var modalExamSelect = document.getElementById('assign-exam-select');
    if (!examTargetSelect || !tbody) return;

    var searchInput = document.getElementById('student-assign-search');
    var groupTabs = document.querySelectorAll('[data-student-group]');
    var jumpButtons = document.querySelectorAll('[data-filter-group-jump]');
    var selectVisibleBtn = document.getElementById('select-visible-students-btn');
    var clearVisibleBtn = document.getElementById('clear-visible-students-btn');
    var saveBtn = document.getElementById('save-student-assignments-btn');
    var countLabel = document.getElementById('assigned-count-label');
    var statusHint = document.getElementById('assign-status-hint');
    var tableWrap = document.getElementById('student-assign-table-wrap');
    var emptyState = document.getElementById('student-assign-empty');

    var exams = [];
    var students = [];
    var assignments = {};
    var selectedExamId = '';
    var draftIds = new Set();
    var activeGroup = 'Todos';
    var searchTerm = '';
    var hasUnsavedChanges = false;

    function getFilteredStudents() {
      var q = searchTerm.toLowerCase();
      return students.filter(function (s) {
        var matchesGroup = activeGroup === 'Todos' || s.group === activeGroup;
        if (!matchesGroup) return false;
        if (!q) return true;
        return (
          s.name.toLowerCase().indexOf(q) !== -1 ||
          s.matricula.toLowerCase().indexOf(q) !== -1 ||
          s.email.toLowerCase().indexOf(q) !== -1 ||
          s.group.toLowerCase().indexOf(q) !== -1
        );
      });
    }

    function updateSummaryStatus() {
      if (countLabel) {
        countLabel.textContent = draftIds.size + ' de ' + students.length + ' habilitados';
      }
      if (statusHint) {
        statusHint.textContent = hasUnsavedChanges
          ? 'Tienes cambios pendientes. Haz clic en "Guardar alumnos asignados" para aplicarlos.'
          : 'Solo los alumnos marcados verán este examen en su portal estudiantil.';
      }
    }

    function renderExamOptions() {
      [examTargetSelect, modalExamSelect].forEach(function (sel) {
        if (!sel) return;
        sel.innerHTML = '';
        exams.forEach(function (ex) {
          var opt = document.createElement('option');
          opt.value = ex.id;
          opt.textContent = ex.title + ' (' + ex.defaultGroup + ')';
          sel.appendChild(opt);
        });
      });
      if (selectedExamId) {
        examTargetSelect.value = selectedExamId;
      }
    }

    function loadDraftForExam(examId) {
      selectedExamId = examId;
      var currentList = Array.isArray(assignments[examId]) ? assignments[examId] : [];
      draftIds = new Set(currentList);
      hasUnsavedChanges = false;
      renderStudentRows();
    }

    function renderStudentRows() {
      var filtered = getFilteredStudents();
      updateSummaryStatus();

      if (!filtered.length) {
        if (tableWrap) tableWrap.hidden = true;
        if (emptyState) emptyState.hidden = false;
        return;
      }

      if (tableWrap) tableWrap.hidden = false;
      if (emptyState) emptyState.hidden = true;

      tbody.innerHTML = '';
      filtered.forEach(function (student) {
        var isAllowed = draftIds.has(student.id);
        var tr = document.createElement('tr');

        var tdCheck = document.createElement('td');
        var cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.checked = isAllowed;
        cb.style.width = '18px';
        cb.style.height = '18px';
        cb.style.accentColor = 'var(--blue-600)';
        cb.style.cursor = 'pointer';
        cb.setAttribute('aria-label', 'Habilitar examen para ' + student.name);

        cb.addEventListener('change', function () {
          if (cb.checked) draftIds.add(student.id);
          else draftIds.delete(student.id);
          hasUnsavedChanges = true;
          renderStudentRows();
        });
        tdCheck.appendChild(cb);

        var tdMat = document.createElement('td');
        tdMat.className = 'font-mono';
        tdMat.textContent = student.matricula;

        var tdName = document.createElement('td');
        tdName.innerHTML =
          '<div style="font-weight:600;">' + escapeText(student.name) + '</div>' +
          '<div class="meta-line" style="margin-top:2px;"><span>' + escapeText(student.email) + '</span></div>';

        var tdGroup = document.createElement('td');
        tdGroup.textContent = student.group;

        var tdStatus = document.createElement('td');
        tdStatus.innerHTML = isAllowed
          ? '<span class="state-text state-text--success">● Autorizado</span>'
          : '<span class="state-text state-text--muted">○ Sin acceso</span>';

        tr.appendChild(tdCheck);
        tr.appendChild(tdMat);
        tr.appendChild(tdName);
        tr.appendChild(tdGroup);
        tr.appendChild(tdStatus);
        tbody.appendChild(tr);
      });
    }

    function setGroupFilter(groupName) {
      activeGroup = groupName;
      groupTabs.forEach(function (tab) {
        tab.classList.toggle('is-active', tab.getAttribute('data-student-group') === groupName);
      });
      renderStudentRows();
    }

    examTargetSelect.addEventListener('change', function () {
      loadDraftForExam(examTargetSelect.value);
    });

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        searchTerm = searchInput.value.trim();
        renderStudentRows();
      });
    }

    groupTabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        setGroupFilter(tab.getAttribute('data-student-group') || 'Todos');
      });
    });

    jumpButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var targetGroup = btn.getAttribute('data-filter-group-jump') || 'Todos';
        setGroupFilter(targetGroup);
        var panel = document.getElementById('student-assignment-panel');
        if (panel && typeof panel.scrollIntoView === 'function') {
          panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });

    if (selectVisibleBtn) {
      selectVisibleBtn.addEventListener('click', function () {
        getFilteredStudents().forEach(function (s) { draftIds.add(s.id); });
        hasUnsavedChanges = true;
        renderStudentRows();
      });
    }

    if (clearVisibleBtn) {
      clearVisibleBtn.addEventListener('click', function () {
        getFilteredStudents().forEach(function (s) { draftIds.delete(s.id); });
        hasUnsavedChanges = true;
        renderStudentRows();
      });
    }

    if (saveBtn) {
      saveBtn.addEventListener('click', async function () {
        if (!selectedExamId) return;
        saveBtn.disabled = true;
        try {
          var ids = Array.from(draftIds);
          var result = await postWithCsrf('/api/profesor/asignaciones', {
            examId: selectedExamId,
            studentIds: ids
          });
          assignments[selectedExamId] = result.studentIds || ids;
          draftIds = new Set(assignments[selectedExamId]);
          hasUnsavedChanges = false;
          renderStudentRows();
          if (window.SecureExamUI) {
            window.SecureExamUI.showToast(
              'Asignación guardada: ' + draftIds.size + ' alumno(s) autorizado(s).'
            );
          }
        } catch (err) {
          if (window.SecureExamUI) {
            window.SecureExamUI.showToast(err.message || 'Error al guardar asignaciones.');
          }
        } finally {
          saveBtn.disabled = false;
        }
      });
    }

    if (assignForm) {
      assignForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        var group = document.getElementById('assign-group-select').value;
        var examId = modalExamSelect ? modalExamSelect.value : selectedExamId;
        var groupIds = students
          .filter(function (s) { return s.group === group; })
          .map(function (s) { return s.id; });

        try {
          var result = await postWithCsrf('/api/profesor/asignaciones', {
            examId: examId,
            studentIds: groupIds
          });
          assignments[examId] = result.studentIds || groupIds;
          if (examId === selectedExamId) {
            loadDraftForExam(examId);
          }
          if (assignDialog) assignDialog.close();
          if (window.SecureExamUI) {
            window.SecureExamUI.showToast(
              'Se habilitaron ' + groupIds.length + ' alumnos del ' + group + '.'
            );
          }
        } catch (err) {
          if (window.SecureExamUI) {
            window.SecureExamUI.showToast(err.message || 'No se pudo asignar el grupo.');
          }
        }
      });
    }

    fetchProfesorAssignments()
      .then(function (data) {
        exams = data.exams || [];
        students = data.students || [];
        assignments = data.assignments || {};
        selectedExamId = exams[0] ? exams[0].id : '';
        renderExamOptions();
        loadDraftForExam(selectedExamId);
      })
      .catch(function (err) {
        if (window.SecureExamUI) {
          window.SecureExamUI.showToast(err.message || 'Error cargando asignaciones.');
        }
      });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initFacultyCharts();
    initQuestionBank();
    initExamBuilder();
    initGradingReview();
    initGroupsAssign();
  });
})();
