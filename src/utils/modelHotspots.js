/** Shared client-side helper to mount numbered 3D component hotspots into <model-viewer>. */

export function renderMhsCard(cardEl, titleText, noteText, closeAria, onClose) {
  cardEl.textContent = '';
  const head = document.createElement('div');
  head.className = 'mhs-card-head';
  const title = document.createElement('b');
  title.textContent = titleText;
  const closeBtn = document.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'mhs-close';
  closeBtn.setAttribute('aria-label', closeAria || 'Close');
  closeBtn.textContent = '×';
  closeBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    onClose();
  });
  head.append(title, closeBtn);
  const body = document.createElement('p');
  body.textContent = noteText;
  cardEl.append(head, body);
  cardEl.hidden = false;
}

export function mountModelHotspots(mv, cardEl, list, opts = {}) {
  const { en = false, closeLabel = 'Close' } = opts;
  mv.querySelectorAll('button.mhs').forEach((el) => el.remove());
  cardEl.hidden = true;
  cardEl.textContent = '';
  if (!Array.isArray(list) || !list.length) return { count: 0, clearActive: () => {} };

  const buttons = [];
  const clearActive = () => {
    buttons.forEach((b) => {
      b.classList.remove('active');
      b.setAttribute('aria-pressed', 'false');
    });
    cardEl.hidden = true;
  };

  list.forEach((h, i) => {
    const title = en ? h.labelEn || h.label : h.label;
    const note = en ? h.noteEn || h.note : h.note;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.slot = `hotspot-m-${i}`;
    btn.className = 'mhs';
    btn.dataset.position = `${h.pos[0]}m ${h.pos[1]}m ${h.pos[2]}m`;
    btn.dataset.normal = `${h.norm[0]}m ${h.norm[1]}m ${h.norm[2]}m`;
    btn.setAttribute('aria-pressed', 'false');
    btn.setAttribute('aria-label', title);

    const num = document.createElement('span');
    num.className = 'mhs-num';
    num.textContent = String(i + 1);
    const lbl = document.createElement('span');
    lbl.className = 'mhs-lbl';
    lbl.textContent = title;
    btn.append(num, lbl);

    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const wasActive = btn.classList.contains('active');
      clearActive();
      if (!wasActive) {
        btn.classList.add('active');
        btn.setAttribute('aria-pressed', 'true');
        renderMhsCard(cardEl, `${i + 1}. ${title}`, note, closeLabel, clearActive);
      }
    });

    mv.appendChild(btn);
    buttons.push(btn);
  });

  return { count: list.length, clearActive };
}
