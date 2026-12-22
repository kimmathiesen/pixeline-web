// Touch screens only: a small button that opens the on-screen keyboard, for games that ask for a
// name. Selkies has its own button, but only together with its whole sidebar, which is hidden here.
// This focuses the same hidden field; that must happen directly in the tap for iOS to allow it.
if (navigator.maxTouchPoints > 0) {
  const button = document.createElement('button');
  button.id = 'keyboard-button';
  button.textContent = '\u2328\uFE0E';
  button.setAttribute('aria-label', 'Tastatur');
  button.style.cssText = 'position:fixed;top:8px;right:8px;z-index:3000;width:44px;height:44px;' +
    'padding:0;border:0;border-radius:10px;background:#444;color:#fff;font-size:28px;' +
    'line-height:44px;opacity:.55;touch-action:manipulation';
  button.addEventListener('click', () => {
    const field = document.getElementById('keyboard-input-assist');
    if (!field) return;
    field.removeAttribute('aria-hidden');
    field.value = '';
    field.focus({ preventScroll: true });
    // A tap on the game puts the keyboard away again.
    document.getElementById('overlayInput')
      ?.addEventListener('touchstart', () => field.blur(), { once: true, passive: true });
  });
  document.body.appendChild(button);
}
