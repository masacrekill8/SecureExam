/**
 * SecureExam — Autenticación y Gestión CSRF (JavaScript puro)
 *
 * Cumplimiento de seguridad:
 * - El token CSRF se conserva exclusivamente en memoria (closure de módulo).
 * - Nunca se almacenan contraseñas, cookies ni tokens CSRF en localStorage o sessionStorage.
 * - Todas las solicitudes protegidas envían `credentials: 'same-origin'` y el encabezado `X-CSRFToken`.
 */
(function (global) {
  'use strict';

  var csrfTokenInMemory = null;

  async function fetchCsrfToken(forceRefresh) {
    if (csrfTokenInMemory && !forceRefresh) {
      return csrfTokenInMemory;
    }

    var response = await fetch('/api/auth/csrf', {
      method: 'GET',
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' }
    });

    if (!response.ok) {
      throw new Error('No se pudo obtener el token de seguridad CSRF.');
    }

    var data = await response.json();
    var token = data.csrf_token || data.csrfToken || response.headers.get('X-CSRFToken');
    if (!token) {
      throw new Error('La respuesta de CSRF no incluyó un token válido.');
    }

    csrfTokenInMemory = token;
    return csrfTokenInMemory;
  }

  async function getCurrentUser() {
    var response = await fetch('/api/auth/me', {
      method: 'GET',
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' }
    });

    if (response.status === 401) {
      return { authenticated: false, user: null };
    }
    if (!response.ok) {
      throw new Error('Error al verificar la sesión activa.');
    }
    return response.json();
  }

  async function sendLoginRequest(email, password, token) {
    return fetch('/api/auth/login', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-CSRFToken': token
      },
      body: JSON.stringify({ email: email, password: password })
    });
  }

  async function login(email, password) {
    var token = await fetchCsrfToken(false);
    var response = await sendLoginRequest(email, password, token);

    if (await isCsrfError(response)) {
      token = await fetchCsrfToken(true);
      response = await sendLoginRequest(email, password, token);
    }

    var payload = {};
    try {
      payload = await response.json();
    } catch (_err) {
      payload = {};
    }

    if (!response.ok) {
      var message = payload.error || payload.message || 'Credenciales inválidas o sesión expirada.';
      var err = new Error(message);
      err.status = response.status;
      throw err;
    }

    csrfTokenInMemory = payload.csrf_token || null;
    return payload;
  }

  async function isCsrfError(response) {
    if (response.status !== 400) return false;
    try {
      return (await response.clone().json()).code === 'csrf_invalid';
    } catch (_err) {
      return false;
    }
  }

  async function logout() {
    try {
      var token = await fetchCsrfToken(false);
      await fetch('/api/auth/logout', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
          'X-CSRFToken': token
        }
      });
    } finally {
      csrfTokenInMemory = null;
      window.location.href = '/login';
    }
  }

  function resolveRoleHome(role) {
    switch ((role || '').toLowerCase()) {
      case 'admin':
      case 'administrador':
        return '/admin';
      case 'profesor':
      case 'docente':
        return '/profesor';
      case 'estudiante':
      case 'student':
        return '/estudiante';
      default:
        return '/login';
    }
  }

  function initLoginPage() {
    var form = document.getElementById('login-form');
    if (!form) return;

    var emailInput = document.getElementById('login-email');
    var passwordInput = document.getElementById('login-password');
    var toggleBtn = document.getElementById('toggle-password-btn');
    var submitBtn = document.getElementById('login-submit-btn');
    var errorBanner = document.getElementById('login-error-banner');
    var errorText = document.getElementById('login-error-text');

    // Precargar el token CSRF en memoria al montar el formulario
    fetchCsrfToken(true).catch(function () {
      if (errorBanner && errorText) {
        errorText.textContent = 'No se pudo inicializar el canal seguro CSRF. Recarga la página.';
        errorBanner.hidden = false;
      }
    });

    if (toggleBtn && passwordInput) {
      toggleBtn.addEventListener('click', function () {
        var isHidden = passwordInput.type === 'password';
        passwordInput.type = isHidden ? 'text' : 'password';
        toggleBtn.textContent = isHidden ? 'Ocultar' : 'Mostrar';
        toggleBtn.setAttribute('aria-pressed', String(isHidden));
      });
    }

    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      if (errorBanner) errorBanner.hidden = true;

      var email = (emailInput.value || '').trim();
      var password = passwordInput.value || '';

      if (!email || !password) {
        if (errorBanner && errorText) {
          errorText.textContent = 'Ingresa tu correo institucional y contraseña para continuar.';
          errorBanner.hidden = false;
        }
        return;
      }

      submitBtn.disabled = true;
      var originalText = submitBtn.innerHTML;
      submitBtn.innerHTML = '<span class="spinner" aria-hidden="true"></span><span>Verificando sesión...</span>';

      try {
        var result = await login(email, password);
        var userRole = result && result.user ? result.user.role : '';
        window.location.href = resolveRoleHome(userRole);
      } catch (err) {
        if (errorBanner && errorText) {
          errorText.textContent = err.message || 'No fue posible iniciar sesión.';
          errorBanner.hidden = false;
        }
        submitBtn.disabled = false;
        submitBtn.innerHTML = originalText;
      }
    });
  }

  function initForgotPasswordPage() {
    var form = document.getElementById('recovery-form');
    if (!form) return;

    var emailInput = document.getElementById('recovery-email');
    var formCard = document.getElementById('recovery-form-state');
    var successCard = document.getElementById('recovery-success-state');
    var targetSpan = document.getElementById('recovery-target-email');
    var errorBanner = document.getElementById('recovery-error');

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var email = (emailInput.value || '').trim();
      if (!email || email.indexOf('@') === -1) {
        if (errorBanner) errorBanner.hidden = false;
        return;
      }
      if (errorBanner) errorBanner.hidden = true;
      if (targetSpan) targetSpan.textContent = email;
      if (formCard) formCard.hidden = true;
      if (successCard) successCard.hidden = false;
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initLoginPage();
    initForgotPasswordPage();
  });

  global.SecureExamAuth = {
    fetchCsrfToken: fetchCsrfToken,
    isCsrfError: isCsrfError,
    getCurrentUser: getCurrentUser,
    login: login,
    logout: logout,
    resolveRoleHome: resolveRoleHome
  };
})(window);
