/**
 * BloodConnect - notifications (notifications.js)
 * "Mark Read" and "Delete" update the page in place with fetch(); without JS the
 * same forms do a normal POST and redirect.
 */

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('form[data-ajax]').forEach((form) => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const card = form.closest('[data-notification]');
      try {
        const data = await postJSON(form.action, new FormData(form));
        if (form.dataset.ajax === 'delete') {
          card.remove();
        } else {
          card.classList.remove('notif-unread');
          form.remove();
        }
        updateCounts(data.unread);
      } catch (err) {
        showToast(err.message, 'danger');
      }
    });
  });
});

function updateCounts(unread) {
  const display = document.getElementById('notif-count-display');
  if (display) display.textContent = unread;
  document.querySelectorAll('.nav-bell-count, .sidebar-link.active .sidebar-badge').forEach((b) => {
    if (unread > 0) b.textContent = unread; else b.remove();
  });
  if (!document.querySelector('[data-notification]')) window.location.reload();
}
