// The menu: a page on top of the stream, made as a desktop from 1998. launcher.py on the server says what is going on; this asks
// once a second and shows the menu, a box that says a game is starting, or nothing (then the game is seen).
window.cdMenu = (() => {
  const el = (tag, props = {}, ...children) => {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  };
  const post = (path, what = {}) => fetch('cd/' + path, { method: 'POST', headers: { 'X-CD-Skuffen': '1' }, body: JSON.stringify(what) });
  const remember = (key, value) => { try { localStorage.setItem(key, value); } catch { /* private browsing */ } };
  const recall = key => { try { return localStorage.getItem(key); } catch { return null; } };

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
  const waiting = raised('', () => resume(), 'waiting'), person = raised('', () => open(PLAYERS), 'person');
  const finder = raised('Søg', () => { open(FIND); search.focus(); });
  const menu = el('div', { id: 'cd-menu' }, desk, el('div', { className: 'taskbar' }, start, finder, waiting, message, person, clock));

  // the box in the middle
  const title = el('span'), sign = el('div'), text = el('p'), blocks = el('div', { className: 'blocks' });
  const answer = raised('', () => error ? (error = null, show()) : stop(), 'answer');
  const wait = el('div', { id: 'cd-wait', hidden: true }, el('div', { className: 'cd-window' },
    el('div', { className: 'bar' }, title), el('div', { className: 'body' }, sign, text), blocks, answer));
  wait.setAttribute('role', 'status');
  document.body.append(menu, wait);
  // Selkies listens on the whole window and keeps Enter for itself; what is done in the menu is not
  // for the game. This script runs before Selkies, so this comes first.
  for (const type of ['keydown', 'keyup', 'keypress']) window.addEventListener(type, e => {
    if (!e.target.closest?.('#cd-menu, #cd-wait, #cd-ask')) return;
    e.stopImmediatePropagation();
    if (type === 'keydown' && e.key === 'Escape' && menu.contains(e.target)) open(null);
  }, true);

  // `view` is the name of the series whose folder is open, one of these, or null
  const FIND = '?', RECENT = '!', LOVED = '*', PLAYERS = '&', SAVES = '%';
  let who = recall('cd-player') || '', people = { players: [], played: {}, favourites: {}, version: -1 }, copies = {}, copiesOf = null;
  let view = recall('cd-folder'), series = [], version = -1, state = { state: 'menu' }, asked = null, error = null, stopping = false;
  const byTime = times => Object.keys(times).sort((a, b) => times[b] - times[a]);
  const named = id => (people.players.find(p => p.id === id) || { name: people.standard || 'Alle' }).name;
  const mine = slugs => slugs.map(slug => series.flatMap(s => s.games).find(g => g.slug === slug)).filter(Boolean);
  const recent = () => mine(byTime(people.played[who] || {})).slice(0, 12);
  const loved = () => mine(people.favourites[who] || []);

  // a question in the middle of the screen, over the menu or the game
  const ask = (heading, words, ...answers) => {
    const row = el('div', { className: 'row' });
    const box = el('div', { id: 'cd-ask' }, Object.assign(el('div', { className: 'cd-window' },
      el('div', { className: 'bar', textContent: heading }), el('p', { textContent: words }), row)));
    box.firstChild.setAttribute('role', 'alertdialog');
    for (const [text, action] of answers) row.append(raised(text, () => { box.remove(); action && action(); }));
    document.getElementById('cd-ask')?.remove();
    document.body.append(box);
  };

  const picture = game => game.cover && `url("cd/cover/${game.slug}?${game.cover}")`;
  const file = game => {
    const p = el('div', { className: 'picture' });
    if (game.cover) p.style.backgroundImage = picture(game);
    else p.append(disc());
    const b = el('button', { className: 'file', onclick: () => play(game) }, p, el('span', { textContent: game.name }));
    b.setAttribute('aria-label', game.title);
    const on = (people.favourites[who] || []).includes(game.slug);
    const star = el('button', { className: 'star', textContent: on ? '\u2605' : '\u2606', onclick: () => {
      const list = (people.favourites[who] || []).filter(s => s !== game.slug);
      people.favourites[who] = on ? list : [...list, game.slug];
      draw();
      post('favourite', { who, slug: game.slug, on: !on }).catch(() => {});
    } });
    star.setAttribute('aria-label', 'Favorit: ' + game.title);
    star.setAttribute('aria-pressed', on);
    return el('div', { className: 'entry' }, b, star);
  };

  // who plays: everyone has their own saved games, favourites and last played games
  const choose = id => { who = id; remember('cd-player', id); draw(); };
  const line = (...parts) => el('div', { className: 'line' }, ...parts);
  const drawPlayers = () => {
    const rows = [{ id: '', name: named('') }, ...people.players].map(p => {
      const b = raised(p.name, () => { choose(p.id); open(RECENT); }, 'name');
      b.setAttribute('aria-pressed', p.id === who);
      return line(b, ...(p.id ? [cross('Fjern ' + p.name, () => ask('Fjern ' + p.name + '?',
        'Spillerens gemte spil forsvinder fra menuen.', ['Behold'], ['Fjern', async () => {
          const done = (await post('players/remove', { who: p.id })).ok;
          if (!done) return ask('CD-skuffen', p.name + ' har et spil på pause. Luk det først.', ['OK']);
          if (who === p.id) choose('');
          tick();
        }]))] : []));
    });
    const name = el('input', { type: 'text', maxLength: 20, autocomplete: 'off', placeholder: 'Navn', enterKeyHint: 'done' });
    name.setAttribute('aria-label', 'Navn på ny spiller');
    const add = el('form', { className: 'line', onsubmit: async e => {
      e.preventDefault();
      if (!name.value.trim()) return name.focus();
      const answer = await post('players/add', { name: name.value });
      if (!answer.ok) return ask('CD-skuffen', 'Navnet er brugt, eller der er ikke plads til flere.', ['OK']);
      const { id } = await answer.json();
      name.blur();
      await refresh();
      choose(id);
    } }, name, raised('Ny spiller', null));
    return [el('p', { textContent: 'Hver spiller har sine egne gemte spil og favoritter. Under ' + named('') + ' ligger spillene fra før.' }),
      ...rows, add, line(raised('Gemte spil …', () => open(SAVES)))];
  };
  const when = t => new Date(t * 1000).toLocaleString('da-DK', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
  const drawSaves = () => {
    if (copiesOf !== who) {
      const id = who;
      fetch('cd/saves?who=' + encodeURIComponent(id)).then(r => r.json()).then(got => {
        copies = got; copiesOf = id;
        if (view === SAVES) draw();
      }).catch(() => {});
      return [el('p', { textContent: 'Henter …' })];
    }
    const found = series.flatMap(s => s.games).filter(g => copies[g.slug]);
    return [el('p', { textContent: found.length ? 'CD-skuffen tager en kopi, når et spil lukkes eller sættes på pause. Vælg den, der skal bruges igen.' :
      'Der er ingen kopier endnu. De kommer, når der er spillet.' }),
    ...found.map(g => el('details', {}, el('summary', { textContent: g.title }), ...copies[g.slug].slice().reverse().map((t, i) =>
      raised(when(t) + (i ? '' : ' (nyeste)'), () => ask(g.title, 'Gå tilbage til ' + when(t) + '? Det, der er gemt nu, bliver også liggende som en kopi.',
        ['Annuller'], ['Gå tilbage', async () => {
          const done = (await post('restore', { who, slug: g.slug, time: t })).ok;
          copiesOf = null;
          draw();
          ask(g.title, done ? 'Det gemte spil er sat tilbage.' : 'Det kunne ikke lade sig gøre. Luk spillet, hvis det er på pause, og prøv igen.', ['OK']);
        }]), 'copy'))))];
  };
  const plain = s => s.toLowerCase().normalize('NFC');
  const draw = () => {
    const now = series.find(s => s.name === view);
    const own = [[RECENT, 'Senest spillet', recent()], [LOVED, 'Favoritter', loved()]].filter(([key, , games]) => games.length || view === key);
    icons.replaceChildren(...own.map(([key, name, games]) => {
      const b = el('button', { className: 'icon', onclick: () => open(key) }, folder(picture(games.find(g => g.cover) || {})), el('span', { textContent: name }));
      b.firstChild.append(el('b', { textContent: key === LOVED ? '\u2605' : '\u25b6' }));
      b.setAttribute('aria-pressed', key === view);
      return b;
    }), ...series.map(s => {
      const b = el('button', { className: 'icon', onclick: () => open(s.name) },
        folder(picture(s.games.find(g => g.cover) || {})), el('span', { textContent: s.name }));
      b.setAttribute('aria-pressed', s === now);
      return b;
    }));
    const finding = view === FIND, special = { [FIND]: 'Søg efter et spil', [RECENT]: 'Senest spillet', [LOVED]: 'Favoritter',
      [PLAYERS]: 'Hvem spiller?', [SAVES]: 'Gemte spil: ' + named(who) }[view];
    desk.classList.toggle('open', !!now || !!special);
    desk.lastChild.hidden = !now && !special;
    person.textContent = named(who);
    person.setAttribute('aria-label', 'Spiller: ' + named(who));
    person.setAttribute('aria-pressed', view === PLAYERS);
    find.hidden = !finding;
    finder.setAttribute('aria-pressed', finding);
    heading.textContent = special || (now ? now.name : '');
    files.classList.toggle('list', view === PLAYERS || view === SAVES);
    if (view === PLAYERS || view === SAVES) return files.replaceChildren(...(view === PLAYERS ? drawPlayers : drawSaves)());
    const words = plain(search.value).split(/\s+/).filter(Boolean);
    const shown = view === RECENT ? recent() : view === LOVED ? loved() : !finding ? now ? now.games : [] :
      series.flatMap(s => s.games.filter(g => words.length && words.every(w => plain(s.name + ' ' + g.title).includes(w))));
    files.replaceChildren(...shown.map(file));
    if (finding && words.length && !shown.length) files.append(el('p', { textContent: 'Ingen spil passer til søgningen.' }));
    if (special && !finding && !shown.length) files.append(el('p', { textContent: view === LOVED ? 'Tryk på stjernen ved et spil for at lægge det her.' : 'Her kommer de spil, der er spillet sidst.' }));
  };
  const open = name => {
    view = name;
    if (name === FIND) search.value = '';
    else if (name !== PLAYERS && name !== SAVES) remember('cd-folder', name || '');
    if (name === SAVES) copiesOf = null;
    draw();
    files.scrollTop = 0;
  };
  search.addEventListener('input', () => { draw(); files.scrollTop = 0; });

  const show = () => {
    const busy = asked || ['installing', 'starting'].includes(state.state) && state;
    const inMenu = busy || ['menu', 'paused'].includes(state.state);
    if (!busy) stopping = false;
    menu.hidden = !inMenu;
    menu.inert = !!(busy || error);
    wait.hidden = !busy && !(error && inMenu);
    document.documentElement.classList.toggle('cd-playing', !inMenu);
    waiting.hidden = state.state !== 'paused';
    const what = ' ' + (state.title || '') + (state.who && state.who !== who ? ' (' + named(state.who) + ')' : '');
    if (!waiting.hidden && waiting.lastChild?.textContent !== what) waiting.replaceChildren('\u25b6 Fortsæt', el('span', { textContent: what }));
    const failed = !busy && error;
    title.textContent = failed ? 'CD-skuffen' : busy ? busy.title : '';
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
    if (!['menu', 'paused'].includes(news.state)) error = null;
    if (ended) error = news.error;
    // a game that was on pause is ended first, before the new one starts
    if (asked && news.slug === asked.slug && news.state !== 'paused' || ended) asked = null;
    state = news;
    if (state.size) document.documentElement.style.setProperty('--cd-zoom', 1024 / parseInt(state.size, 10));
    show();
    if (version !== news.version || ended) { // after a game it may have got its first picture
      const got = await (await fetch('cd/games')).json();
      ({ series, version } = got);
      redraw = true;
    }
    if (people.version !== news.players) {
      people = await (await fetch('cd/players', { cache: 'no-store' })).json();
      if (who && !people.players.some(p => p.id === who)) choose('');
      redraw = true;
    }
    // not while someone is writing a name
    if (redraw && !(view === PLAYERS && files.contains(document.activeElement) && document.activeElement.value)) {
      if (view === null && series.length && recent().length) view = RECENT;
      if (view === RECENT && !drawn && !recent().length) view = null;
      drawn = true;
      draw();
      redraw = false;
    }
  };
  let next, redraw = false, drawn = false;
  const tick = async () => {
    clearTimeout(next);
    try { if (!document.hidden) await refresh(); } catch { /* offline for a moment */ }
    clearTimeout(next);
    next = setTimeout(tick, 1000);
  };
  const play = game => {
    if (asked) return;
    if (state.state !== 'paused' || (state.slug === game.slug && state.who === who)) return begin(game);
    ask(state.title + ' er på pause', 'Det bliver lukket, når et andet spil startes. Det, der ikke er gemt i spillet, går tabt.',
      ['Annuller'], ['Fortsæt det', resume], ['Start det nye', () => begin(game)]);
  };
  const resume = async () => {
    try { await post('resume'); } catch { /* the next tick tells */ }
    tick();
  };
  const pause = async () => {
    try { await post('pause'); } catch { /* the next tick tells */ }
    tick();
  };
  const begin = async game => {
    search.blur();
    asked = game;
    error = null;
    show();
    try {
      const answer = await post('play/' + game.slug, { who });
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
  return { ask, stop, pause, canPause: () => state.state === 'playing' };
})();
