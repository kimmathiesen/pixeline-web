// The menu: a page on top of the stream, made as a desktop from 1998. launcher.py on the server says what is going on; this asks
// once a second and shows the menu, a box that says a game is starting, or nothing (then the game is seen).
window.cdMenu = (() => {
  const el = (tag, props = {}, ...children) => {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  };
  const post = path => fetch('cd/' + path, { method: 'POST', headers: { 'X-CD-Skuffen': '1' } });

  const folder = picture => {
    const f = el('div', { className: 'cd-folder' });
    if (picture) f.append(Object.assign(el('i'), { style: `background-image: ${picture}` }));
    return f;
  };
  const disc = () => el('div', { className: 'cd-disc' });
  const raised = (text, onclick, name = '') => el('button', { className: 'cd-raised ' + name, textContent: text, onclick });
  const cross = (label, onclick) => {
    const b = raised('\u2715', onclick);
    b.setAttribute('aria-label', label);
    return b;
  };

  // the desktop: folders, one window (a series or the search), and the taskbar
  const icons = el('nav', { className: 'icons' });
  const heading = el('span'), files = el('div', { className: 'files' });
  const search = el('input', { type: 'search', autocomplete: 'off', enterKeyHint: 'search', placeholder: 'Skriv lidt af navnet' });
  search.setAttribute('aria-label', 'Søg efter et spil');
  const find = el('div', { className: 'find' }, search);
  const desk = el('div', { className: 'desk' }, icons,
    el('div', { className: 'cd-window window' }, el('div', { className: 'bar' }, heading, cross('Luk vinduet', () => open(null))), find, files));
  const start = raised('', () => open(null), 'start'), message = el('div', { className: 'message' }), clock = el('div', { className: 'clock' });
  start.append(disc(), 'CD-skuffen');
  const finder = raised('Søg', () => { open(FIND); search.focus(); });
  const menu = el('div', { id: 'cd-menu' }, desk, el('div', { className: 'taskbar' }, start, finder, message, clock));

  // the box in the middle
  const title = el('span'), sign = el('div'), text = el('p'), blocks = el('div', { className: 'blocks' });
  const answer = raised('', () => error ? (error = null, show()) : stop(), 'answer');
  const wait = el('div', { id: 'cd-wait', hidden: true }, el('div', { className: 'cd-window' },
    el('div', { className: 'bar' }, title), el('div', { className: 'body' }, sign, text), blocks, answer));
  wait.setAttribute('role', 'status');
  document.body.append(menu, wait);
  // Selkies listens on the whole window; what is done in the menu is not for the game
  for (const type of ['keydown', 'keyup', 'keypress']) for (const box of [menu, wait]) box.addEventListener(type, e => e.stopPropagation());

  const FIND = '?'; // `view` is the name of the series whose folder is open, FIND, or null
  let view = null, series = [], version = -1, state = { state: 'menu' }, asked = null, error = null, stopping = false;
  try { view = localStorage.getItem('cd-folder'); } catch { /* private browsing */ }

  const picture = game => game.cover && `url("cd/cover/${game.slug}?${game.cover}")`;
  const file = game => {
    const p = el('div', { className: 'picture' });
    if (game.cover) p.style.backgroundImage = picture(game);
    else p.append(disc());
    const b = el('button', { className: 'file', onclick: () => play(game) }, p, el('span', { textContent: game.name }));
    b.setAttribute('aria-label', game.title);
    return b;
  };
  const plain = s => s.toLowerCase().normalize('NFC');
  const draw = () => {
    const now = series.find(s => s.name === view);
    icons.replaceChildren(...series.map(s => {
      const b = el('button', { className: 'icon', onclick: () => open(s.name) },
        folder(picture(s.games.find(g => g.cover) || {})), el('span', { textContent: s.name }));
      b.setAttribute('aria-pressed', s === now);
      return b;
    }));
    const finding = view === FIND;
    desk.classList.toggle('open', !!now || finding);
    desk.lastChild.hidden = !now && !finding;
    find.hidden = !finding;
    finder.setAttribute('aria-pressed', finding);
    heading.textContent = finding ? 'Søg efter et spil' : now ? now.name : '';
    const words = plain(search.value).split(/\s+/).filter(Boolean);
    const shown = !finding ? now ? now.games : [] :
      series.flatMap(s => s.games.filter(g => words.length && words.every(w => plain(s.name + ' ' + g.title).includes(w))));
    files.replaceChildren(...shown.map(file));
    if (finding && words.length && !shown.length) files.append(el('p', { textContent: 'Ingen spil passer til søgningen.' }));
  };
  const open = name => {
    view = name;
    if (name === FIND) search.value = '';
    else try { localStorage.setItem('cd-folder', name || ''); } catch { /* it opens on the desktop next time */ }
    draw();
    files.scrollTop = 0;
  };
  search.addEventListener('input', () => { draw(); files.scrollTop = 0; });
  menu.addEventListener('keydown', e => e.key === 'Escape' && open(null));

  const show = () => {
    const waiting = asked || ['installing', 'starting'].includes(state.state) && state;
    const inMenu = waiting || state.state === 'menu';
    if (!waiting) stopping = false;
    menu.hidden = !inMenu;
    menu.inert = !!(waiting || error);
    wait.hidden = !waiting && !(error && inMenu);
    document.documentElement.classList.toggle('cd-playing', !inMenu);
    const failed = !waiting && error;
    title.textContent = failed ? 'CD-skuffen' : waiting ? waiting.title : '';
    text.textContent = failed || (stopping ? 'Lukker …' : state.state === 'installing' ?
      'Gøres klar første gang. Det kan tage et par minutter.' : 'Læser fra cd-rommen …');
    if (sign.className !== (failed ? 'cross' : 'cd-disc')) { sign.className = failed ? 'cross' : 'cd-disc'; sign.textContent = failed ? '\u2715' : ''; }
    blocks.hidden = !!failed;
    answer.textContent = failed ? 'OK' : 'Annuller';
    answer.disabled = !failed && stopping;
    message.textContent = state.message || '';
    clock.textContent = new Date().toLocaleTimeString('da-DK', { hour: '2-digit', minute: '2-digit' });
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
    stopping = true;
    show();
    try { await post('stop'); } catch { stopping = false; }
    tick();
  };
  document.addEventListener('visibilitychange', tick);
  tick();
  return { stop };
})();
