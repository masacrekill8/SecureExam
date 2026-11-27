/**
 * SecureExam — Utilidades compartidas de interfaz (Sidebar, Modales, Toasts)
 */
(function (global) {
  'use strict';

  function showToast(message, durationMs) {
    var region = document.getElementById('toast-region');
    if (!region) return;

    var item = document.createElement('div');
    item.className = 'toast-item';
    item.setAttribute('role', 'status');
    item.textContent = message;

    var closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'btn btn-sm btn-dark-ghost';
    closeBtn.style.minHeight = '28px';
    closeBtn.style.padding = '2px 8px';
    closeBtn.textContent = 'Cerrar';
    closeBtn.addEventListener('click', function () {
      item.remove();
    });

    item.appendChild(closeBtn);
    region.appendChild(item);

    setTimeout(function () {
      if (item.parentNode) item.remove();
    }, durationMs || 4200);
  }

  function initSidebarDrawer() {
    var sidebar = document.getElementById('app-sidebar');
    var openBtn = document.getElementById('mobile-menu-btn');
    var backdrop = document.getElementById('sidebar-backdrop');
    if (!sidebar || !openBtn || !backdrop) return;

    function openDrawer() {
      sidebar.classList.add('is-open');
      backdrop.classList.add('is-visible');
      openBtn.setAttribute('aria-expanded', 'true');
    }

    function closeDrawer() {
      sidebar.classList.remove('is-open');
      backdrop.classList.remove('is-visible');
      openBtn.setAttribute('aria-expanded', 'false');
    }

    openBtn.addEventListener('click', function () {
      if (sidebar.classList.contains('is-open')) {
        closeDrawer();
      } else {
        openDrawer();
      }
    });

    backdrop.addEventListener('click', closeDrawer);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && sidebar.classList.contains('is-open')) {
        closeDrawer();
      }
    });
  }

  function initLogoutButtons() {
    var buttons = document.querySelectorAll('[data-action="logout"]');
    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        btn.disabled = true;
        if (global.SecureExamAuth) {
          global.SecureExamAuth.logout();
        } else {
          window.location.href = '/login';
        }
      });
    });
  }

  function initDialogs() {
    document.querySelectorAll('[data-open-dialog]').forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        var targetId = trigger.getAttribute('data-open-dialog');
        var dialog = document.getElementById(targetId);
        if (dialog && typeof dialog.showModal === 'function') {
          dialog.showModal();
        }
      });
    });

    document.querySelectorAll('[data-close-dialog]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var dialog = btn.closest('dialog');
        if (dialog && typeof dialog.close === 'function') {
          dialog.close();
        }
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initSidebarDrawer();
    initLogoutButtons();
    initDialogs();
  });

  global.SecureExamUI = {
    showToast: showToast
  };
})(window);
