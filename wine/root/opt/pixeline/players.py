"""The players: each has their own saved games, favourites and last played games. Which one plays is
chosen on each tablet. There is always one with id '', who has the games from before: "Alle", or the name
that 'standard' gives in the file."""
import glob, json, os, re, shutil, threading, time
import discs, prefixes, saves

FILE = '/config/spillere.json'
MOST, LENGTH = 12, 20
lock = threading.Lock()
version = 0  # the pages ask for the list again when this changes


def read():
    try:
        with open(FILE, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return dict(players=[], played={}, favourites={})


def change(edit):
    global version
    with lock:
        data = read()
        result = edit(data)
        prefixes.write(FILE, json.dumps(data, ensure_ascii=False, indent=1))
        version += 1
        return result


def exists(who):
    return who == '' or any(p['id'] == who for p in read()['players'])


def add(name):
    """A new player; returns the id, or None if the name cannot be used."""
    name = re.sub(r'[\x00-\x1f\x7f]', '', ' '.join(str(name).split()))[:LENGTH].strip()

    def edit(data):
        if not name or len(data['players']) >= MOST or name.lower() in [
                (data.get('standard') or 'Alle').lower(), *(p['name'].lower() for p in data['players'])]:
            return None
        base = discs.slugify(name) or 'spiller'
        taken = {p['id'] for p in data['players']}
        who = next(i for i in [base] + [f'{base}-{n}' for n in range(2, MOST + 2)] if i not in taken)
        data['players'].append(dict(id=who, name=name))
        return who
    return change(edit)


def remove(who):
    """Take a player away. The copies of their saved games go to saves/.slettet, in case it was a mistake."""
    def edit(data):
        data['players'] = [p for p in data['players'] if p['id'] != who]
        for part in ('played', 'favourites'):
            data[part].pop(who, None)
    change(edit)
    for prefix in glob.glob(os.path.join(prefixes.HOME, '*@' + who)):
        shutil.rmtree(prefix, ignore_errors=True)
    with saves.lock:
        saves.forget(who)
        kept = os.path.join(saves.HOME, who)
        if os.path.isdir(kept):
            os.makedirs(os.path.join(saves.HOME, '.slettet'), exist_ok=True)
            os.rename(kept, os.path.join(saves.HOME, '.slettet', f'{who}-{int(time.time())}'))


def played(who, slug):
    change(lambda data: data['played'].setdefault(who, {}).update({slug: int(time.time())}))


def favourite(who, slug, on):
    def edit(data):
        mine = [s for s in data['favourites'].get(who, []) if s != slug]
        data['favourites'][who] = mine + [slug] if on else mine
    change(edit)
