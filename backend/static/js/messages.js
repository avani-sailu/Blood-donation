/**
 * BloodConnect - messaging (messages.js)
 * Sends chat messages with fetch() (falls back to a normal form POST without JS),
 * polls the server every few seconds for replies, and filters the conversation list.
 * The prototype's simulated auto-reply is gone: replies now come from the real user.
 */

document.addEventListener('DOMContentLoaded', () => {
  setupConversationSearch();

  const container = document.getElementById('chat-messages-container');
  const form = document.getElementById('chat-form');
  if (!container || !form) return;

  const input = document.getElementById('chat-text-input');
  const pollUrl = container.dataset.pollUrl;
  container.scrollTop = container.scrollHeight;

  const lastId = () => {
    const ids = [...container.querySelectorAll('[data-id]')].map((n) => Number(n.dataset.id));
    return ids.length ? Math.max(...ids) : 0;
  };

  function bubble(msg, pending = false) {
    const div = document.createElement('div');
    div.className = `message-bubble ${msg.mine ? 'message-outgoing' : 'message-incoming'}${pending ? ' sending' : ''}`;
    if (msg.id) div.dataset.id = msg.id;
    const body = document.createElement('div');
    msg.content.split('\n').forEach((line, i) => {
      if (i) body.appendChild(document.createElement('br'));
      body.appendChild(document.createTextNode(line));
    });
    const time = document.createElement('span');
    time.className = 'message-time';
    time.textContent = msg.time || 'Sending…';
    div.append(body, time);
    return div;
  }

  function append(node) {
    const empty = document.getElementById('chat-empty');
    if (empty) empty.remove();
    container.appendChild(node);
    container.scrollTop = container.scrollHeight;
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    const pending = bubble({ content: text, mine: true }, true);
    append(pending);
    input.value = '';
    try {
      const data = await postJSON(form.action, { content: text });
      if (container.querySelector(`[data-id="${data.message.id}"]`)) {
        pending.remove(); // a poll already delivered it
      } else {
        pending.replaceWith(bubble(data.message));
      }
    } catch (err) {
      pending.remove();
      input.value = text;
      showToast(err.message, 'danger');
    }
  });

  if (pollUrl) {
    let busy = false;
    setInterval(async () => {
      if (busy || document.hidden) return;
      busy = true;
      try {
        const data = await getJSON(`${pollUrl}?after=${lastId()}`);
        data.messages.forEach((m) => {
          if (!container.querySelector(`[data-id="${m.id}"]`)) append(bubble(m));
        });
      } catch (err) { /* network hiccup: try again next tick */ }
      busy = false;
    }, 5000);
  }
});

function setupConversationSearch() {
  const search = document.getElementById('chat-search');
  if (!search) return;
  search.addEventListener('input', () => {
    const q = search.value.toLowerCase().trim();
    document.querySelectorAll('#chat-conversations-list [data-search]').forEach((a) => {
      a.parentElement.style.display = !q || a.dataset.search.includes(q) ? '' : 'none';
    });
  });
}
