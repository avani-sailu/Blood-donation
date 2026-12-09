/**
 * BloodConnect - shared UI helpers (main.js)
 *
 * Data, auth and business rules live on the Django server. This file only handles
 * UI behaviour shared by every page: toasts, flash messages, mobile nav, modals,
 * password show/hide, confirm-before-submit, auto-submitting filters and a small
 * fetch() helper that sends the CSRF token.
 */

document.addEventListener('DOMContentLoaded', () => {
  setupToastContainer();
  setupNavbar();
  setupModals();
  setupPasswordToggles();
  setupConfirmForms();
  setupAutoSubmit();
  showFlashMessages();
});

/* ---------- Navbar ---------- */
function setupNavbar() {
  const navMenu = document.getElementById('navbar-menu');
  const hamburger = document.getElementById('hamburger-btn');
  if (hamburger && navMenu) {
    hamburger.addEventListener('click', () => navMenu.classList.toggle('mobile-open'));
  }
}

/* ---------- Toasts (built with textContent: server text is never parsed as HTML) ---------- */
function setupToastContainer() {
  if (!document.getElementById('toast-container')) {
    const container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }
}

function showToast(message, type = 'info') {
  setupToastContainer();
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;

  const icon = document.createElement('span');
  icon.style.fontSize = '18px';
  icon.style.fontWeight = 'bold';
  icon.textContent = type === 'success' ? '✓' : type === 'danger' ? '⚠' : 'ℹ';
  const text = document.createElement('span');
  text.textContent = message;
  toast.append(icon, text);
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

/* Django messages framework -> toasts */
function showFlashMessages() {
  const box = document.getElementById('djangoMessages');
  if (!box) return;
  const levelMap = { success: 'success', error: 'danger', warning: 'danger', info: 'info', debug: 'info' };
  box.querySelectorAll('[data-level]').forEach((el) => {
    showToast(el.textContent.trim(), levelMap[el.dataset.level] || 'info');
  });
}

/* ---------- Modals ---------- */
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) modal.classList.add('active');
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) modal.classList.remove('active');
}

function setupModals() {
  document.addEventListener('click', (e) => {
    const opener = e.target.closest('[data-modal-open]');
    if (opener) {
      openModal(opener.dataset.modalOpen);
      return;
    }
    const closer = e.target.closest('[data-modal-close], .modal-close');
    if (closer) {
      const modal = closer.closest('.modal-overlay');
      if (modal) modal.classList.remove('active');
      return;
    }
    if (e.target.classList && e.target.classList.contains('modal-overlay')) {
      e.target.classList.remove('active');
    }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-overlay.active').forEach((m) => m.classList.remove('active'));
    }
  });
}

/* ---------- Password show / hide ---------- */
function setupPasswordToggles() {
  document.querySelectorAll('.password-toggle-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const input = document.getElementById(btn.getAttribute('data-target'));
      if (!input) return;
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.textContent = show ? '🔒' : '👁';
    });
  });
}

/* ---------- <form data-confirm="..."> asks before submitting ---------- */
function setupConfirmForms() {
  document.addEventListener('submit', (e) => {
    const form = e.target;
    if (form.dataset && form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
      e.preventDefault();
    }
  }, true);
}

/* ---------- Filters: selects submit on change, text inputs after a pause ---------- */
function setupAutoSubmit() {
  document.querySelectorAll('select[data-autosubmit]').forEach((sel) => {
    sel.addEventListener('change', () => sel.form && sel.form.submit());
  });
  document.querySelectorAll('[data-autosubmit-search]').forEach((input) => {
    let timer;
    input.addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        sessionStorage.setItem('bc_focus', input.name);
        input.form && input.form.submit();
      }, 600);
    });
  });
  // Put the caret back in the box the user was typing in.
  const focusName = sessionStorage.getItem('bc_focus');
  if (focusName) {
    sessionStorage.removeItem('bc_focus');
    const el = document.querySelector(`[data-autosubmit-search][name="${focusName}"]`);
    if (el) {
      el.focus();
      const len = el.value.length;
      el.setSelectionRange(len, len);
    }
  }
}

/* ---------- fetch() helpers ---------- */
function getCsrfToken() {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  if (m) return decodeURIComponent(m[1]);
  const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
  return input ? input.value : '';
}

async function postJSON(url, data) {
  const body = data instanceof FormData ? data : new URLSearchParams(data || {});
  const res = await fetch(url, {
    method: 'POST',
    body,
    credentials: 'same-origin',
    headers: { 'X-CSRFToken': getCsrfToken(), 'X-Requested-With': 'XMLHttpRequest', Accept: 'application/json' },
  });
  const payload = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(payload.error || `Request failed (${res.status})`);
  return payload;
}

async function getJSON(url) {
  const res = await fetch(url, {
    credentials: 'same-origin',
    headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'application/json' },
  });
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.json();
}
