/**
 * SecureExam — Monitor de integridad en sala de evaluación (JavaScript puro)
 *
 * Reglas activas:
 * 1. Inactividad del mouse durante 30 segundos consecutivos -> cancela el examen.
 * 2. Cambio de pestaña o pérdida de visibilidad/foco de ventana -> cancela el examen.
 * 3. Movimientos anómalos o erráticos del mouse (sacudidas rápidas / zig-zag violento
 *    o saltos anormales de velocidad) -> cancela el examen.
 */
(function (global) {
  'use strict';

  var INACTIVITY_LIMIT_MS = 30000;
  var WINDOW_MS = 1600;
  var MIN_STEP_PX = 12;
  var REVERSAL_DOT_THRESHOLD = -0.35; // ángulo > ~110 grados
  var REVERSALS_TRIGGER_COUNT = 6;
  var REVERSALS_MIN_DISTANCE_PX = 1200;
  var JUMP_SPEED_PX_PER_MS = 6.5;
  var JUMP_MIN_DISTANCE_PX = 320;
  var JUMP_TRIGGER_COUNT = 4;

  function createErraticMouseDetector() {
    var samples = [];

    return {
      reset: function () {
        samples = [];
      },
      recordMove: function (x, y, nowMs) {
        var ts = typeof nowMs === 'number' ? nowMs : Date.now();
        var cutoff = ts - WINDOW_MS;
        samples = samples.filter(function (s) { return s.t >= cutoff; });

        var last = samples.length ? samples[samples.length - 1] : null;
        if (last) {
          var dx = x - last.x;
          var dy = y - last.y;
          var dist = Math.hypot(dx, dy);
          if (dist < MIN_STEP_PX) {
            return { erratic: false, reason: null };
          }
        }

        samples.push({ x: x, y: y, t: ts });
        if (samples.length < 3) {
          return { erratic: false, reason: null };
        }

        var reversals = 0;
        var totalDist = 0;
        var highSpeedJumps = 0;
        var prevDx = null;
        var prevDy = null;
        var prevLen = 0;

        for (var i = 1; i < samples.length; i++) {
          var s0 = samples[i - 1];
          var s1 = samples[i];
          var vx = s1.x - s0.x;
          var vy = s1.y - s0.y;
          var len = Math.hypot(vx, vy);
          var dt = Math.max(1, s1.t - s0.t);
          totalDist += len;

          if (len >= JUMP_MIN_DISTANCE_PX && (len / dt) >= JUMP_SPEED_PX_PER_MS) {
            highSpeedJumps += 1;
          }

          if (prevDx !== null && prevLen > 0 && len > 0) {
            var dot = (prevDx * vx + prevDy * vy) / (prevLen * len);
            if (dot <= REVERSAL_DOT_THRESHOLD) {
              reversals += 1;
            }
          }

          prevDx = vx;
          prevDy = vy;
          prevLen = len;
        }

        if (reversals >= REVERSALS_TRIGGER_COUNT && totalDist >= REVERSALS_MIN_DISTANCE_PX) {
          return {
            erratic: true,
            reason: 'Se detectaron movimientos bruscos y erráticos del mouse (zig-zag acelerado).'
          };
        }

        if (highSpeedJumps >= JUMP_TRIGGER_COUNT) {
          return {
            erratic: true,
            reason: 'Se detectaron saltos anómalos de desplazamiento en el puntero del mouse.'
          };
        }

        return { erratic: false, reason: null };
      }
    };
  }

  function createExamProctor(options) {
    var onCancel = options && typeof options.onCancel === 'function' ? options.onCancel : function () {};
    var onInactivityTick = options && typeof options.onInactivityTick === 'function' ? options.onInactivityTick : function () {};
    var inactivityLimitMs = (options && options.inactivityLimitMs) || INACTIVITY_LIMIT_MS;

    var active = false;
    var cancelled = false;
    var lastMouseActivityMs = Date.now();
    var checkIntervalId = null;
    var detector = createErraticMouseDetector();
    var blurTimerId = null;

    function triggerCancel(code, title, detail) {
      if (!active || cancelled) return;
      cancelled = true;
      stop();
      onCancel({
        code: code,
        title: title,
        detail: detail,
        timestamp: new Date().toLocaleTimeString('es-MX', { hour12: false })
      });
    }

    function handleMouseMove(event) {
      if (!active || cancelled) return;
      var now = Date.now();
      lastMouseActivityMs = now;
      onInactivityTick(Math.ceil(inactivityLimitMs / 1000));

      var check = detector.recordMove(event.clientX, event.clientY, now);
      if (check.erratic) {
        triggerCancel(
          'ERRATIC_MOUSE',
          'Movimientos anómalos del mouse',
          check.reason
        );
      }
    }

    function handleMouseAction() {
      if (!active || cancelled) return;
      lastMouseActivityMs = Date.now();
      onInactivityTick(Math.ceil(inactivityLimitMs / 1000));
    }

    function handleVisibilityChange() {
      if (!active || cancelled) return;
      if (document.hidden || document.visibilityState === 'hidden') {
        triggerCancel(
          'TAB_SWITCH',
          'Cambio de pestaña detectado',
          'Abandonaste o cambiaste la pestaña del navegador durante una evaluación activa.'
        );
      }
    }

    function handleWindowBlur() {
      if (!active || cancelled) return;
      // Verificación breve para evitar falsos positivos con controles nativos internos
      clearTimeout(blurTimerId);
      blurTimerId = setTimeout(function () {
        if (!active || cancelled) return;
        if (document.hidden || !document.hasFocus()) {
          triggerCancel(
            'WINDOW_BLUR',
            'Pérdida de foco o cambio de ventana',
            'La ventana del examen perdió el enfoque activo durante la sesión supervisada.'
          );
        }
      }, 120);
    }

    function start() {
      if (active || cancelled) return;
      active = true;
      lastMouseActivityMs = Date.now();
      detector.reset();
      onInactivityTick(Math.ceil(inactivityLimitMs / 1000));

      document.addEventListener('mousemove', handleMouseMove, { passive: true });
      document.addEventListener('mousedown', handleMouseAction, { passive: true });
      document.addEventListener('wheel', handleMouseAction, { passive: true });
      document.addEventListener('visibilitychange', handleVisibilityChange);
      global.addEventListener('blur', handleWindowBlur);

      checkIntervalId = setInterval(function () {
        if (!active || cancelled) return;
        var elapsed = Date.now() - lastMouseActivityMs;
        var remainingSec = Math.max(0, Math.ceil((inactivityLimitMs - elapsed) / 1000));
        onInactivityTick(remainingSec);

        if (elapsed >= inactivityLimitMs) {
          triggerCancel(
            'MOUSE_INACTIVITY',
            'Inactividad de mouse por 30 segundos',
            'No se detectó movimiento ni interacción del mouse durante 30 segundos continuos.'
          );
        }
      }, 250);
    }

    function stop() {
      active = false;
      clearInterval(checkIntervalId);
      clearTimeout(blurTimerId);
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mousedown', handleMouseAction);
      document.removeEventListener('wheel', handleMouseAction);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      global.removeEventListener('blur', handleWindowBlur);
    }

    return {
      start: start,
      stop: stop,
      isCancelled: function () { return cancelled; }
    };
  }

  global.SecureExamProctoring = {
    INACTIVITY_LIMIT_MS: INACTIVITY_LIMIT_MS,
    createErraticMouseDetector: createErraticMouseDetector,
    createExamProctor: createExamProctor
  };
})(typeof window !== 'undefined' ? window : globalThis);
