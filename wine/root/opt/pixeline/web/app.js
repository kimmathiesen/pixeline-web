// Makes the stream usable as an app on a tablet's home screen, where there is no browser bar:
// one small button that opens "Menu" (end the game), "Tastatur" (on-screen keyboard) and "Piletaster" (arrows and space).
(() => {
  const css = `
    #cd-bar { position: fixed; top: 6px; right: 6px; z-index: 3000; display: flex; flex-direction: column;
      align-items: flex-end; gap: 8px; font: 600 17px -apple-system, "Segoe UI", sans-serif; }
    #cd-bar button, #cd-ask button { min-height: 48px; padding: 0 18px; border: 0; border-radius: 12px;
      font: inherit; color: #fff; background: #16393d; touch-action: manipulation; -webkit-user-select: none; }
    #cd-toggle { width: 44px; min-height: 44px !important; padding: 0 !important; opacity: .7; }
    #cd-bar.open #cd-toggle { opacity: 1; }
    #cd-bar:not(.open) .item { display: none; }
    #cd-ask { position: fixed; inset: 0; z-index: 3001; display: flex; align-items: center;
      justify-content: center; background: rgba(0,0,0,.6); font: 18px -apple-system, "Segoe UI", sans-serif; }
    #cd-ask > div { max-width: 420px; margin: 16px; padding: 24px; border-radius: 16px; background: #fff7e0;
      color: #222; line-height: 1.4; }
    #cd-ask h2 { margin: 0 0 8px; font-size: 22px; }
    #cd-ask p { margin: 0 0 20px; }
    #cd-ask .row { display: flex; gap: 12px; justify-content: flex-end; }
    #cd-ask .no { background: #ddd3b5; color: #222; }
    #cd-ask .yes { background: #c8102e; }
    .cd-keys { position: fixed; bottom: 10px; z-index: 2999; display: none; gap: 6px; opacity: .6; }
    .cd-pad .cd-keys { display: grid; }
    #cd-arrows { right: 10px; grid-template: "a u b" 60px "l d r" 60px / 60px 60px 60px; }
    #cd-space { left: 10px; grid-template: "s" 60px / 130px; }
    .cd-keys button { border: 0; border-radius: 12px; color: #fff; background: #16393d; font: 26px sans-serif;
      touch-action: none; -webkit-user-select: none; user-select: none; }
    .cd-keys button.down { background: #c8102e; }
    /* only the part in use, in the middle of the 1024x768 screen, enlarged; the rest is cut off */
    #videoStream, #videoCanvas, #overlayInput { transform: scale(var(--cd-zoom, 1.28));
      clip-path: inset(calc(50% - 50% / var(--cd-zoom, 1.28))); }
    html, body { overflow: hidden; overscroll-behavior: none; -webkit-touch-callout: none; }`;
  document.head.append(Object.assign(document.createElement('style'), { textContent: css }));

  const button = (text, label, action, name = 'item') => {
    const b = Object.assign(document.createElement('button'), { textContent: text, className: name });
    b.setAttribute('aria-label', label);
    b.addEventListener('click', action);
    return b;
  };
  const bar = Object.assign(document.createElement('div'), { id: 'cd-bar' });
  const close = () => bar.classList.remove('open');
  const toggle = button('\u2261', 'Knapper', () => bar.classList.toggle('open'), '');
  toggle.id = 'cd-toggle';
  toggle.style.fontSize = '28px';

  const send = (type, key, code, keyCode) => (document.getElementById('overlayInput') || window).dispatchEvent(
    new KeyboardEvent(type, { key, code, keyCode, which: keyCode, bubbles: true, cancelable: true }));
  // The launcher watches for this key (see QUIT_KEY in launcher.py); no game uses it.
  const quit = () => {
    send('keydown', 'F20', 'F20', 131);
    setTimeout(send, 400, 'keyup', 'F20', 'F20', 131);
  };
  const ask = () => {
    close();
    const box = Object.assign(document.createElement('div'), { id: 'cd-ask' });
    box.innerHTML = '<div role="dialog" aria-modal="true"><h2>Tilbage til menuen?</h2>' +
      '<p>Nogle spil gemmer kun, når de sluttes med deres egen STOP- eller Slut-knap.</p>' +
      '<div class="row"></div></div>';
    const done = () => box.remove();
    box.querySelector('.row').append(button('Bliv her', 'Bliv her', done, 'no'),
      button('Til menuen', 'Til menuen', () => { done(); quit(); }, 'yes'));
    document.body.append(box);
  };

  // Selkies has its own keyboard button, but only together with its whole sidebar, which is hidden.
  // This focuses the same hidden field; iOS allows that only directly in the tap.
  const keyboard = () => {
    close();
    const field = document.getElementById('keyboard-input-assist');
    if (!field) return;
    field.removeAttribute('aria-hidden');
    field.value = '';
    field.focus({ preventScroll: true });
    document.getElementById('overlayInput') // a tap on the game puts it away again
      ?.addEventListener('touchstart', () => field.blur(), { once: true, passive: true });
  };

  // Some games are played with the arrow keys and space: buttons that hold the key as long as they are held.
  const pad = (id, keys) => {
    const box = Object.assign(document.createElement('div'), { id, className: 'cd-keys' });
    for (const [text, label, area, ...key] of keys) {
      const b = button(text, label, () => {}, '');
      b.style.gridArea = area;
      const up = () => b.classList.contains('down') && (b.classList.remove('down'), send('keyup', ...key));
      b.addEventListener('pointerdown', e => {
        e.preventDefault();
        b.setPointerCapture(e.pointerId);
        b.classList.add('down');
        send('keydown', ...key);
      });
      for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(type, up);
      b.addEventListener('contextmenu', e => e.preventDefault());
      box.append(b);
    }
    document.body.append(box);
  };
  pad('cd-arrows', [['\u25b2', 'Pil op', 'u', 'ArrowUp', 'ArrowUp', 38], ['\u25c0', 'Pil venstre', 'l', 'ArrowLeft', 'ArrowLeft', 37],
    ['\u25bc', 'Pil ned', 'd', 'ArrowDown', 'ArrowDown', 40], ['\u25b6', 'Pil h\u00f8jre', 'r', 'ArrowRight', 'ArrowRight', 39]]);
  pad('cd-space', [['\u2423', 'Mellemrum', 's', ' ', 'Space', 32]]);
  const arrows = () => { close(); document.documentElement.classList.toggle('cd-pad'); };

  bar.append(toggle, button('Menu', 'Tilbage til menuen', ask));
  if (navigator.maxTouchPoints > 0) bar.append(button('Tastatur', 'Vis tastatur', keyboard),
    button('Piletaster', 'Vis eller skjul piletaster', arrows));
  document.body.append(bar);
  document.addEventListener('pointerdown', e => bar.contains(e.target) || close(), true);

  // The launcher notes here how large the game's picture is, see screen.py.
  setInterval(async () => {
    if (document.hidden) return;
    try {
      const size = await (await fetch('cd-screen.txt', { cache: 'no-store' })).text();
      const width = parseInt(size, 10);
      if (width) document.documentElement.style.setProperty('--cd-zoom', 1024 / width);
    } catch { /* offline for a moment */ }
  }, 1000);

  // Selkies sends nothing when a finger lands and the whole click when it lifts. Some games ignore a
  // press on a button they have not seen the pointer on yet, so the pointer goes there at once.
  document.addEventListener('touchstart', e => {
    const game = document.getElementById('overlayInput'), t = e.touches[0];
    if (e.target !== game || e.touches.length !== 1) return;
    game.dispatchEvent(new MouseEvent('mousemove', { clientX: t.clientX, clientY: t.clientY,
      screenX: t.screenX, screenY: t.screenY, bubbles: true, cancelable: true }));
  }, { capture: true, passive: true });

  // Keep the tablet awake while playing; the lock is lost whenever the app is left.
  let lock = null;
  const awake = async () => {
    if (lock || document.hidden || !navigator.wakeLock) return;
    try {
      lock = await navigator.wakeLock.request('screen');
      lock.addEventListener('release', () => { lock = null; });
    } catch { /* not allowed right now; the next tap tries again */ }
  };
  document.addEventListener('pointerdown', awake, true);
  document.addEventListener('visibilitychange', awake);
})();
