/**
 * BloodConnect - Find Donors map (donors.js)
 * Draws the prototype's "donor radar": a stylised, city-level map with one pin per
 * donor in the current results. Data comes from the server via json_script and is
 * inserted with textContent, never innerHTML.
 */

document.addEventListener('DOMContentLoaded', () => {
  const canvas = document.getElementById('donors-map-canvas');
  const dataEl = document.getElementById('donor-map-data');
  if (!canvas || !dataEl) return;
  renderMap(canvas, JSON.parse(dataEl.textContent));
});

function el(tag, styles = {}, text = '') {
  const node = document.createElement(tag);
  Object.assign(node.style, styles);
  if (text) node.textContent = text;
  return node;
}

function renderMap(canvas, donors) {
  const map = el('div', {
    position: 'relative', width: '100%', height: '320px', overflow: 'hidden',
    background: 'linear-gradient(180deg, #E8F4F8 0%, #D1E9F1 100%)',
    borderRadius: 'var(--radius-md)', border: '1px solid #B0BEC5',
  });

  // Grid lines
  const grid = el('div', {
    position: 'absolute', inset: '0', opacity: '0.3',
    backgroundImage: 'linear-gradient(#90A4AE 1px, transparent 1px), linear-gradient(90deg, #90A4AE 1px, transparent 1px)',
    backgroundSize: '40px 40px',
  });
  const radar = el('div', {
    position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%, -50%)',
    width: '120px', height: '120px', borderRadius: '50%',
    border: '2px dashed rgba(229, 57, 53, 0.4)', pointerEvents: 'none',
  });
  map.append(grid, radar);

  donors.forEach((d, idx) => {
    // Stable pseudo-geographic placement (same formula as the prototype).
    const left = 25 + ((idx * 28 + d.name.length * 7) % 60);
    const top = 20 + ((idx * 23 + (d.city || '').length * 9) % 60);
    const pin = el('a', {
      position: 'absolute', left: `${left}%`, top: `${top}%`, transform: 'translate(-50%, -100%)',
      textAlign: 'center', zIndex: '10', textDecoration: 'none',
    });
    pin.href = d.url;
    pin.title = `${d.name} (${d.blood}) – ${d.city || 'Unknown city'}`;

    const label = el('div', {
      background: 'var(--color-primary)', color: 'white', fontSize: '11px', fontWeight: '800',
      padding: '3px 7px', borderRadius: 'var(--radius-pill)', boxShadow: '0 3px 8px rgba(0,0,0,0.3)',
      display: 'inline-flex', alignItems: 'center', gap: '3px',
    }, `🩸 ${d.blood || '?'}`);
    const dot = el('div', {
      width: '10px', height: '10px', background: 'var(--color-primary)', margin: '0 auto',
      borderRadius: '50%', border: '2px solid white', boxShadow: '0 2px 4px rgba(0,0,0,0.2)',
    });
    const name = el('div', {
      fontSize: '11px', fontWeight: '700', color: 'var(--color-text)', textShadow: '0 1px 2px white', marginTop: '2px',
    }, d.name);
    pin.append(label, dot, name);
    map.appendChild(pin);
  });

  const legend = el('div', {
    position: 'absolute', bottom: '12px', left: '16px', background: 'rgba(255,255,255,0.9)',
    padding: '6px 12px', borderRadius: 'var(--radius-pill)', fontSize: '11.5px', fontWeight: '600',
    color: 'var(--color-text)', boxShadow: 'var(--shadow-sm)',
  }, donors.length ? '🗺️ Donor radar – click a pin to open the profile' : '🗺️ No donors match the current filters');
  map.appendChild(legend);

  canvas.replaceChildren(map);
}
