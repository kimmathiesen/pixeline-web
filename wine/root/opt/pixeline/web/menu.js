// The menu: a page on top of the stream. launcher.py on the server says what is going on; this asks
// once a second and shows the menu, a waiting picture, or nothing (then the game is seen).
window.cdMenu = (() => {
  const el = (tag, props = {}, ...children) => {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  };
  const post = path => fetch('cd/' + path, { method: 'POST', headers: { 'X-CD-Skuffen': '1' } });

  const search = el('input', { type: 'search', placeholder: 'Søg', autocomplete: 'off', enterKeyHint: 'search' });
  search.setAttribute('aria-label', 'Søg efter et spil');
  const nav = el('nav'), note = el('p', { className: 'note' }), list = el('div');
  const heading = el('h1', { textContent: 'CD-skuffen' });
  const menu = el('div', { id: 'cd-menu' }, el('header', {}, el('div', { className: 'top' }, heading, search), nav), note, list);

  const title = el('h2'), text = el('p');
  const cancel = el('button', { textContent: 'Tilbage til menuen', onclick: () => stop() });
  const wait = el('div', { id: 'cd-wait', hidden: true }, el('div', { className: 'cd-disc' }), title, text, cancel);
  wait.setAttribute('role', 'status');
  document.body.append(menu, wait);
  // Selkies listens on the whole window; what is done in the menu is not for the game
  for (const type of ['keydown', 'keyup', 'keypress']) for (const box of [menu, wait]) box.addEventListener(type, e => e.stopPropagation());

  let series = [], version = -1, state = { state: 'menu' }, asked = null, error = null;

  const card = game => {
    const picture = el('div', { className: 'picture' });
    if (game.cover) picture.style.backgroundImage = `url("cd/cover/${game.slug}?${game.cover}")`;
    else picture.append(el('div', { className: 'cd-disc' }));
    const b = el('button', { className: 'card', onclick: () => play(game) }, picture, el('div', { className: 'name', textContent: game.name }));
    b.setAttribute('aria-label', game.title);
    return b;
  };
  const plain = s => s.toLowerCase().normalize('NFC');
  const draw = () => {
    const words = plain(search.value).split(/\s+/).filter(Boolean);
    const shown = series.map(s => ({ name: s.name, games: s.games.filter(g => words.every(w => plain(s.name + ' ' + g.title).includes(w))) }))
      .filter(s => s.games.length);
    const sections = shown.map(s => el('section', {}, el('h2', { textContent: s.name }), el('div', { className: 'cards' }, ...s.games.map(card))));
    nav.replaceChildren(...(shown.length > 1 ? shown : []).map((s, i) => el('button', { textContent: s.name,
      onclick: () => menu.scrollTo({ top: sections[i].offsetTop - menu.querySelector('header').offsetHeight, behavior: 'smooth' }) })));
    list.replaceChildren(...sections);
    if (words.length && !shown.length) list.append(el('p', { className: 'note', textContent: 'Ingen spil passer til søgningen.' }));
  };
  search.addEventListener('input', () => { draw(); menu.scrollTop = 0; });

  const show = () => {
    const waiting = asked || ['installing', 'starting'].includes(state.state) && state;
    const inMenu = !waiting && state.state === 'menu';
    menu.hidden = !inMenu;
    wait.hidden = !waiting;
    document.documentElement.classList.toggle('cd-playing', !waiting && !inMenu);
    if (waiting) {
      title.textContent = waiting.title;
      text.textContent = cancel.disabled ? 'Lukker …' : state.state === 'installing' ?
        'Gøres klar første gang. Det kan tage et par minutter.' : 'Starter …';
    } else cancel.disabled = false;
    note.textContent = error || state.message || '';
    note.classList.toggle('error', !!error);
  };

  const refresh = async () => {
    const news = await (await fetch('cd/state', { cache: 'no-store' })).json();
    const ended = state.state !== 'menu' && news.state === 'menu';
    if (news.state !== 'menu') error = null;
    if (ended) error = news.error;
    if (asked && news.state !== 'menu' || ended) asked = null;
    state = news;
    if (state.size) document.documentElement.style.setProperty('--cd-zoom', 1024 / parseInt(state.size, 10));
    show();
    if (version !== news.version || ended) { // after a game it may have got its first picture
      const got = await (await fetch('cd/games')).json();
      ({ series, version } = got);
      draw();
    }
  };
  let next;
  const tick = async () => {
    clearTimeout(next);
    try { if (!document.hidden) await refresh(); } catch { /* offline for a moment */ }
    clearTimeout(next);
    next = setTimeout(tick, 1000);
  };
  const play = async game => {
    if (asked) return;
    search.blur();
    asked = game;
    error = null;
    show();
    try {
      const answer = await post('play/' + game.slug);
      if (!answer.ok) asked = null; // another device was first: the state tells what it plays
    } catch {
      asked = null;
      error = 'Ingen forbindelse til CD-skuffen.';
      show();
    }
    tick();
  };
  const stop = async () => {
    cancel.disabled = true;
    show();
    try { await post('stop'); } catch { cancel.disabled = false; }
    tick();
  };
  document.addEventListener('visibilitychange', tick);
  tick();
  return { stop };
})();
