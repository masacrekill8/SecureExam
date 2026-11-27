/**
 * SecureExam — Módulo Estudiante y Sala de Evaluación (JavaScript puro)
 */
(function () {
  'use strict';

  var EXAM_QUESTIONS = [
    {
      id: 1,
      type: 'single',
      points: 20,
      topic: 'Seguridad Web',
      stem: '¿Cuál es la finalidad principal del encabezado X-CSRFToken en solicitudes POST enviadas a un backend Flask-WTF?',
      options: [
        'Cifrar la contraseña del usuario antes de enviarla en texto plano.',
        'Validar que la petición proviene legítimamente del mismo origen autenticado y evitar falsificación entre sitios.',
        'Almacenar la cookie de sesión directamente dentro de localStorage.',
        'Comprimir la respuesta JSON enviada por el servidor PostgreSQL.'
      ]
    },
    {
      id: 2,
      type: 'single',
      points: 20,
      topic: 'Autenticación y Sesiones',
      stem: '¿Por qué es una buena práctica configurar las cookies de sesión con el atributo HttpOnly?',
      options: [
        'Impide que scripts de JavaScript del lado cliente lean el identificador de sesión ante un ataque XSS.',
        'Permite que la cookie sea compartida libremente entre dominios externos.',
        'Elimina la necesidad de utilizar HTTPS en producción.',
        'Duplica la velocidad de consulta en tablas SQLAlchemy.'
      ]
    },
    {
      id: 3,
      type: 'multiple',
      points: 20,
      topic: 'Bases de Datos Relacionales',
      stem: 'Selecciona las propiedades que forman parte del modelo ACID en transacciones de PostgreSQL:',
      options: [
        'Atomicidad (Atomicity)',
        'Consistencia (Consistency)',
        'Aislamiento (Isolation)',
        'Volatilidad (Volatility)'
      ]
    },
    {
      id: 4,
      type: 'single',
      points: 20,
      topic: 'Arquitectura REST',
      stem: '¿Qué código de estado HTTP debe devolver /api/auth/me cuando no existe una sesión válida activa?',
      options: [
        '200 OK con cuerpo vacío',
        '302 Found hacia /static',
        '401 Unauthorized',
        '503 Service Unavailable'
      ]
    },
    {
      id: 5,
      type: 'open',
      points: 20,
      topic: 'Diseño Seguro',
      stem: 'Describe brevemente dos controles técnicos que garantizan la integridad durante una evaluación en línea.'
    }
  ];

  function formatCountdown(totalSeconds) {
    var safe = Math.max(0, Math.floor(totalSeconds));
    var mins = Math.floor(safe / 60);
    var secs = safe % 60;
    return String(mins).padStart(2, '0') + ':' + String(secs).padStart(2, '0');
  }

  function initStudentDashboard() {
    var listEl = document.getElementById('student-assigned-exams-list');
    var emptyEl = document.getElementById('student-assigned-exams-empty');
    var countEl = document.getElementById('student-available-count');

    if (listEl) {
      fetch('/api/estudiante/examenes', {
        method: 'GET',
        credentials: 'same-origin',
        headers: { 'Accept': 'application/json' }
      })
        .then(function (res) {
          if (!res.ok) throw new Error('No se pudieron cargar tus exámenes.');
          return res.json();
        })
        .then(function (data) {
          var exams = data.exams || [];
          if (countEl) countEl.textContent = String(exams.length);
          listEl.innerHTML = '';

          if (!exams.length) {
            if (emptyEl) emptyEl.hidden = false;
            return;
          }
          if (emptyEl) emptyEl.hidden = true;

          exams.forEach(function (exam, idx) {
            var row = document.createElement('div');
            row.className = 'divider-row';

            var info = document.createElement('div');
            var title = document.createElement('div');
            title.style.fontWeight = '600';
            title.style.fontSize = '1rem';
            title.textContent = exam.title;

            var meta = document.createElement('div');
            meta.className = 'meta-line';
            meta.style.marginTop = '4px';

            var profSpan = document.createElement('span');
            profSpan.textContent = exam.professor;
            var sep1 = document.createElement('span');
            sep1.className = 'meta-sep';
            sep1.textContent = '·';
            var durSpan = document.createElement('span');
            durSpan.className = 'font-mono';
            durSpan.textContent = exam.durationMinutes + ' min';
            var sep2 = document.createElement('span');
            sep2.className = 'meta-sep';
            sep2.textContent = '·';
            var qSpan = document.createElement('span');
            qSpan.textContent = exam.questionCount + ' preguntas';
            var sep3 = document.createElement('span');
            sep3.className = 'meta-sep';
            sep3.textContent = '·';
            var winSpan = document.createElement('span');
            winSpan.className = 'state-text ' + (idx === 0 ? 'state-text--warning' : 'state-text--info');
            winSpan.textContent = exam.windowLabel;

            meta.appendChild(profSpan);
            meta.appendChild(sep1);
            meta.appendChild(durSpan);
            meta.appendChild(sep2);
            meta.appendChild(qSpan);
            meta.appendChild(sep3);
            meta.appendChild(winSpan);

            info.appendChild(title);
            info.appendChild(meta);

            var link = document.createElement('a');
            link.href = '/estudiante/examen/instrucciones?exam=' + encodeURIComponent(exam.id);
            link.className = 'btn btn-sm ' + (idx === 0 ? 'btn-primary' : 'btn-secondary');
            link.textContent = 'Ver instrucciones';

            row.appendChild(info);
            row.appendChild(link);
            listEl.appendChild(row);
          });
        })
        .catch(function () {
          if (countEl) countEl.textContent = '0';
          if (emptyEl) emptyEl.hidden = false;
        });
    }

    if (!window.SecureExamCharts) return;
    var perfEl = document.getElementById('student-performance-chart');
    if (perfEl) {
      window.SecureExamCharts.renderAreaChart(
        'student-performance-chart',
        ['Parcial 1', 'Quiz 2', 'Lab 3', 'Parcial 2', 'Simulacro'],
        [82, 88, 85, 91, 94],
        ' pts'
      );
    }
  }

  function initInstructionsGate() {
    var pledge = document.getElementById('honor-pledge-checkbox');
    var startBtn = document.getElementById('start-exam-btn');
    if (!pledge || !startBtn) return;

    function sync() {
      startBtn.disabled = !pledge.checked;
    }

    pledge.addEventListener('change', sync);
    startBtn.addEventListener('click', function () {
      if (pledge.checked) {
        var examId = startBtn.getAttribute('data-exam-id') || '';
        var suffix = examId ? ('?exam=' + encodeURIComponent(examId)) : '';
        window.location.href = '/estudiante/examen/presentar' + suffix;
      }
    });
    sync();
  }

  function initExamRoom() {
    var stage = document.getElementById('exam-question-stage');
    if (!stage) return;

    var currentIdx = 0;
    var answers = {};
    var flagged = {};
    var initialTimerText = (document.getElementById('exam-timer-display')?.textContent || '45:00').trim();
    var initialMinutes = parseInt(initialTimerText.split(':')[0], 10) || 45;
    var remainingSeconds = initialMinutes * 60;

    var timerBox = document.getElementById('exam-timer-box');
    var timerDisplay = document.getElementById('exam-timer-display');
    var navGrid = document.getElementById('exam-navigator-grid');
    var progressLabel = document.getElementById('exam-progress-label');
    var progressBar = document.getElementById('exam-progress-bar');

    var qNumberEl = document.getElementById('question-number-label');
    var qTopicEl = document.getElementById('question-topic-label');
    var qPointsEl = document.getElementById('question-points-label');
    var qStemEl = document.getElementById('question-stem-text');
    var qInputContainer = document.getElementById('question-input-container');

    var flagBtn = document.getElementById('flag-question-btn');
    var prevBtn = document.getElementById('prev-question-btn');
    var nextBtn = document.getElementById('next-question-btn');
    var finishTrigger = document.getElementById('open-submit-dialog-btn');
    var submitDialog = document.getElementById('submit-exam-dialog');
    var summaryAnsweredEl = document.getElementById('submit-summary-answered');
    var summaryUnansweredEl = document.getElementById('submit-summary-unanswered');
    var confirmSubmitBtn = document.getElementById('confirm-submit-exam-btn');

    function isAnswered(qId) {
      var val = answers[qId];
      if (Array.isArray(val)) return val.length > 0;
      if (typeof val === 'string') return val.trim().length > 0;
      return typeof val === 'number';
    }

    function updateProgressAndNavigator() {
      var answeredCount = EXAM_QUESTIONS.filter(function (q) { return isAnswered(q.id); }).length;
      if (progressLabel) {
        progressLabel.textContent = answeredCount + ' de ' + EXAM_QUESTIONS.length + ' respondidas';
      }
      if (progressBar) {
        progressBar.style.width = ((answeredCount / EXAM_QUESTIONS.length) * 100) + '%';
      }

      if (!navGrid) return;
      navGrid.innerHTML = '';
      EXAM_QUESTIONS.forEach(function (q, idx) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'nav-cell';
        if (idx === currentIdx) btn.classList.add('is-current');
        else if (flagged[q.id]) btn.classList.add('is-flagged');
        else if (isAnswered(q.id)) btn.classList.add('is-answered');

        btn.textContent = String(idx + 1);
        btn.setAttribute('aria-label', 'Ir a pregunta ' + (idx + 1));
        btn.addEventListener('click', function () {
          currentIdx = idx;
          renderQuestion();
        });
        navGrid.appendChild(btn);
      });
    }

    function renderQuestion() {
      var q = EXAM_QUESTIONS[currentIdx];
      if (!q) return;

      qNumberEl.textContent = 'Pregunta ' + (currentIdx + 1) + ' de ' + EXAM_QUESTIONS.length;
      qTopicEl.textContent = q.topic;
      qPointsEl.textContent = q.points + ' puntos';
      qStemEl.textContent = q.stem;

      if (flagBtn) {
        var isFlagged = !!flagged[q.id];
        flagBtn.textContent = isFlagged ? 'Marcada para revisión' : 'Marcar para revisión';
        flagBtn.classList.toggle('btn-violet-outline', isFlagged);
        flagBtn.classList.toggle('btn-secondary', !isFlagged);
        flagBtn.setAttribute('aria-pressed', String(isFlagged));
      }

      if (prevBtn) prevBtn.disabled = currentIdx === 0;
      if (nextBtn) {
        nextBtn.textContent = currentIdx === EXAM_QUESTIONS.length - 1 ? 'Revisar entrega' : 'Siguiente pregunta';
      }

      qInputContainer.innerHTML = '';

      if (q.type === 'single' || q.type === 'multiple') {
        var stack = document.createElement('div');
        stack.className = 'options-stack';

        q.options.forEach(function (optText, optIdx) {
          var label = document.createElement('label');
          label.className = 'option-choice';

          var input = document.createElement('input');
          input.type = q.type === 'single' ? 'radio' : 'checkbox';
          input.name = 'exam-q-' + q.id;
          input.value = String(optIdx);

          if (q.type === 'single') {
            input.checked = answers[q.id] === optIdx;
          } else {
            var arr = Array.isArray(answers[q.id]) ? answers[q.id] : [];
            input.checked = arr.indexOf(optIdx) !== -1;
          }

          if (input.checked) label.classList.add('is-selected');

          input.addEventListener('change', function () {
            if (q.type === 'single') {
              answers[q.id] = optIdx;
              stack.querySelectorAll('.option-choice').forEach(function (el) { el.classList.remove('is-selected'); });
              label.classList.add('is-selected');
            } else {
              var currentArr = Array.isArray(answers[q.id]) ? answers[q.id].slice() : [];
              if (input.checked && currentArr.indexOf(optIdx) === -1) currentArr.push(optIdx);
              if (!input.checked) currentArr = currentArr.filter(function (v) { return v !== optIdx; });
              answers[q.id] = currentArr;
              label.classList.toggle('is-selected', input.checked);
            }
            updateProgressAndNavigator();
          });

          var textSpan = document.createElement('span');
          textSpan.textContent = optText;

          label.appendChild(input);
          label.appendChild(textSpan);
          stack.appendChild(label);
        });

        qInputContainer.appendChild(stack);
      } else {
        var field = document.createElement('div');
        field.className = 'form-field';
        var lbl = document.createElement('label');
        lbl.className = 'form-label';
        lbl.setAttribute('for', 'open-answer-textarea');
        lbl.textContent = 'Tu respuesta argumentada';

        var textarea = document.createElement('textarea');
        textarea.id = 'open-answer-textarea';
        textarea.className = 'form-textarea';
        textarea.rows = 6;
        textarea.placeholder = 'Redacta tu respuesta de forma clara y estructurada...';
        textarea.value = typeof answers[q.id] === 'string' ? answers[q.id] : '';

        textarea.addEventListener('input', function () {
          answers[q.id] = textarea.value;
          updateProgressAndNavigator();
        });

        field.appendChild(lbl);
        field.appendChild(textarea);
        qInputContainer.appendChild(field);
      }

      updateProgressAndNavigator();
    }

    if (flagBtn) {
      flagBtn.addEventListener('click', function () {
        var q = EXAM_QUESTIONS[currentIdx];
        flagged[q.id] = !flagged[q.id];
        renderQuestion();
      });
    }

    if (prevBtn) {
      prevBtn.addEventListener('click', function () {
        if (currentIdx > 0) {
          currentIdx -= 1;
          renderQuestion();
        }
      });
    }

    function openSubmitModal() {
      var answeredCount = EXAM_QUESTIONS.filter(function (q) { return isAnswered(q.id); }).length;
      var unanswered = EXAM_QUESTIONS.length - answeredCount;
      if (summaryAnsweredEl) summaryAnsweredEl.textContent = String(answeredCount);
      if (summaryUnansweredEl) summaryUnansweredEl.textContent = String(unanswered);
      if (submitDialog && typeof submitDialog.showModal === 'function') {
        submitDialog.showModal();
      }
    }

    if (nextBtn) {
      nextBtn.addEventListener('click', function () {
        if (currentIdx < EXAM_QUESTIONS.length - 1) {
          currentIdx += 1;
          renderQuestion();
        } else {
          openSubmitModal();
        }
      });
    }

    if (finishTrigger) {
      finishTrigger.addEventListener('click', openSubmitModal);
    }

    var workspaceEl = document.getElementById('exam-workspace');
    var cancelledViewEl = document.getElementById('exam-cancelled-view');
    var cancelledTitleEl = document.getElementById('cancelled-reason-title');
    var cancelledDetailEl = document.getElementById('cancelled-reason-detail');
    var cancelledTimeEl = document.getElementById('cancelled-timestamp');
    var inactivityEl = document.getElementById('proctor-inactivity-countdown');
    var tabStatusEl = document.getElementById('proctor-tab-status');
    var mouseStatusEl = document.getElementById('proctor-mouse-status');
    var examTimerInterval = null;
    var proctor = null;

    if (confirmSubmitBtn) {
      confirmSubmitBtn.addEventListener('click', function () {
        if (proctor) proctor.stop();
        clearInterval(examTimerInterval);
        window.location.href = '/estudiante/examen/confirmacion';
      });
    }

    // Temporizador en tiempo real
    function tickTimer() {
      if (timerDisplay) timerDisplay.textContent = formatCountdown(remainingSeconds);
      if (timerBox) {
        timerBox.classList.toggle('is-warning', remainingSeconds <= 300 && remainingSeconds > 60);
        timerBox.classList.toggle('is-critical', remainingSeconds <= 60);
      }
      if (remainingSeconds > 0) {
        remainingSeconds -= 1;
      }
    }

    if (window.SecureExamProctoring) {
      proctor = window.SecureExamProctoring.createExamProctor({
        inactivityLimitMs: window.SecureExamProctoring.INACTIVITY_LIMIT_MS,
        onInactivityTick: function (sec) {
          if (!inactivityEl) return;
          inactivityEl.textContent = sec + 's';
          inactivityEl.style.color = sec <= 10 ? 'var(--crimson-700)' : '';
        },
        onCancel: function (info) {
          clearInterval(examTimerInterval);
          if (submitDialog && submitDialog.open) submitDialog.close();
          if (finishTrigger) finishTrigger.hidden = true;
          if (timerBox) timerBox.classList.add('is-critical');
          if (workspaceEl) workspaceEl.hidden = true;
          if (cancelledViewEl) cancelledViewEl.hidden = false;
          if (cancelledTitleEl) cancelledTitleEl.textContent = 'Examen cancelado: ' + info.title;
          if (cancelledDetailEl) cancelledDetailEl.textContent = info.detail;
          if (cancelledTimeEl) cancelledTimeEl.textContent = info.timestamp;
          if (tabStatusEl && (info.code === 'TAB_SWITCH' || info.code === 'WINDOW_BLUR')) {
            tabStatusEl.className = 'state-text state-text--danger';
            tabStatusEl.textContent = '▲ Infracción';
          }
          if (mouseStatusEl && (info.code === 'ERRATIC_MOUSE' || info.code === 'MOUSE_INACTIVITY')) {
            mouseStatusEl.className = 'state-text state-text--danger';
            mouseStatusEl.textContent = '▲ Anomalía';
          }
        }
      });
      proctor.start();
    }

    tickTimer();
    examTimerInterval = setInterval(tickTimer, 1000);
    renderQuestion();
  }

  function initHistoryModal() {
    var detailBtns = document.querySelectorAll('[data-result-detail]');
    var dialog = document.getElementById('result-detail-dialog');
    if (!detailBtns.length || !dialog) return;

    var titleEl = document.getElementById('result-dialog-title');
    var scoreEl = document.getElementById('result-dialog-score');
    var feedbackEl = document.getElementById('result-dialog-feedback');

    detailBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (titleEl) titleEl.textContent = btn.getAttribute('data-exam-name') || 'Detalle de evaluación';
        if (scoreEl) scoreEl.textContent = btn.getAttribute('data-exam-score') || '92 / 100';
        if (feedbackEl) feedbackEl.textContent = btn.getAttribute('data-exam-feedback') || '';
        dialog.showModal();
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initStudentDashboard();
    initInstructionsGate();
    initExamRoom();
    initHistoryModal();
  });
})();
