/**
 * BloodConnect - blood request pages (requests.js)
 * Opens the "Confirm Blood Donation Acceptance" popup for whichever Accept button
 * was clicked. The popup's form posts to the server, which enforces every rule
 * (own request, duplicates, inactive requests, eligibility checkbox).
 */

document.addEventListener('DOMContentLoaded', () => {
  const modal = document.getElementById('accept-modal');
  const form = document.getElementById('accept-form');
  if (!modal || !form) return;

  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-accept]');
    if (!btn) return;
    form.action = btn.dataset.url;
    document.getElementById('accept-patient').textContent = btn.dataset.patient;
    document.getElementById('accept-blood').textContent = btn.dataset.blood;
    document.getElementById('accept-hospital').textContent = btn.dataset.hospital;
    form.reset();
    openModal('accept-modal');
  });

  form.addEventListener('submit', (e) => {
    const check = document.getElementById('accept-eligibility-check');
    if (check && !check.checked) {
      e.preventDefault();
      showToast('Please confirm medical eligibility.', 'danger');
    }
  });
});
