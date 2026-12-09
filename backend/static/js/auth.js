/**
 * BloodConnect - auth pages (auth.js)
 * Login, signup and password pages. The server validates everything; this file
 * only adds the password-strength meter, live "passwords match" feedback and the
 * development-only demo login buttons.
 */

document.addEventListener('DOMContentLoaded', () => {
  setupStrengthMeter();
  setupConfirmMatch();
  setupDemoButtons();
});

function setupStrengthMeter() {
  const input = document.getElementById('signup-password');
  const bar = document.getElementById('strength-progress');
  const text = document.getElementById('strength-text');
  if (!input || !bar || !text) return;

  input.addEventListener('input', () => {
    const val = input.value;
    let score = 0;
    if (val.length >= 6) score++;
    if (val.length >= 10) score++;
    if (/[A-Z]/.test(val)) score++;
    if (/[0-9]/.test(val)) score++;
    if (/[^A-Za-z0-9]/.test(val)) score++;

    let width = '25%', color = '#E53935', label = 'Weak password';
    if (score > 3) { width = '100%'; color = '#2E7D32'; label = 'Strong password'; }
    else if (score > 1) { width = '60%'; color = '#FFA000'; label = 'Medium strength'; }
    bar.style.width = val ? width : '0';
    bar.style.backgroundColor = color;
    text.textContent = val ? label : 'Password strength indicator';
    text.style.color = val ? color : '';
  });
}

function setupConfirmMatch() {
  const pw = document.getElementById('signup-password');
  const confirm = document.getElementById('signup-confirm');
  const feedback = document.getElementById('confirm-feedback');
  if (!pw || !confirm || !feedback) return;
  const check = () => {
    const mismatch = confirm.value && pw.value !== confirm.value;
    confirm.classList.toggle('is-invalid', mismatch);
    feedback.classList.toggle('show', mismatch);
    if (mismatch) feedback.textContent = 'Passwords do not match.';
  };
  pw.addEventListener('input', check);
  confirm.addEventListener('input', check);
}

/* Demo buttons (only rendered when DEBUG is on): fill the login form and submit it. */
function setupDemoButtons() {
  const form = document.getElementById('login-form');
  if (!form) return;
  document.querySelectorAll('[data-demo-email]').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.getElementById('login-identifier').value = btn.dataset.demoEmail;
      document.getElementById('login-password').value = btn.dataset.demoPassword;
      form.submit();
    });
  });
}
