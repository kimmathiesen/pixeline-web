"""The program in the Selkies stream. The menu itself is a web page (web/app.js); this gives it the list
of games, starts and ends them when it asks, and holds the black window they are shown in. It
answers on 127.0.0.1 only; front.py passes the page's requests on."""
import json, os, re, threading, traceback, urllib.parse
import tkinter as tk
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import covers, discs, player, players, prefixes, saves

PORT = 3002


class Stage:
    """The black window that fills the stream, with a frame in the middle for the game's screen."""
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(os.environ.get('TITLE', 'CD-skuffen'))
        self.root.attributes('-fullscreen', True)
        self.root.configure(bg='black')
        self.frame = None

    def __call__(self, size):
        """Make the frame, in place of the last one, and return its X window."""
        ready, made = threading.Event(), []

        def make():
            if self.frame:
                self.frame.destroy()
            w, h = (int(n) for n in size.split('x'))
            self.frame = tk.Frame(self.root, width=w, height=h, bg='black')
            self.frame.place(relx=0.5, rely=0.5, anchor='center')
            self.root.update_idletasks()
            made.append(self.frame.winfo_id())
            self.root.focus_force()
            ready.set()
        self.root.after(0, make)
        if not ready.wait(20):
            raise RuntimeError('intet vindue til spillet')
        return made[0]


class Menu:
    def __init__(self, player):
        self.player, self.games, self.version, self.message = player, {}, 0, 'Gør klar …'

    def load(self):
        try:
            self.say('Gør Wine klar …')
            prefixes.prepare()
            self.say('Ser efter spil …')
            discs.load(self.say, self.publish)
            self.say(None if self.games else 'Ingen spil fundet. Læg diskenes ISO-filer i ISO-mappen, '
                                             'og genstart containeren.')
        except Exception as e:
            traceback.print_exc()
            self.say(f'CD-skuffen kunne ikke gøres klar: {e}')

    def say(self, text):
        self.message = text

    def publish(self, games):
        if games.keys() != self.games.keys():
            self.games, self.version = games, self.version + 1

    def list(self):
        def card(name, game):
            picture = covers.picture_file(game['slug'])
            return dict(slug=game['slug'], name=name, title=game['title'],
                        cover=int(os.path.getmtime(picture)) if picture else None)
        return [dict(name=name, games=[card(*g) for g in games]) for name, games in discs.menu(self.games)]


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    menu = player = None

    def log_message(self, *args):
        pass

    def answer(self, code, body=b'', kind='application/json', cache='no-store'):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', cache)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/cd/state':
            return self.answer(200, dict(self.player.state, version=self.menu.version, message=self.menu.message,
                                         players=players.version))
        if path == '/cd/games':
            return self.answer(200, dict(version=self.menu.version, series=self.menu.list()))
        if path == '/cd/players':
            return self.answer(200, dict(players.read(), version=players.version))
        if path == '/cd/saves':  # {slug: [time, ...]} of a player's games
            who = urllib.parse.parse_qs(self.path.partition('?')[2]).get('who', [''])[0]
            return self.answer(200, {slug: found for slug in self.menu.games if (found := saves.times(slug, who))}
                               if players.exists(who) else {})
        cover = re.fullmatch(r'/cd/cover/([a-z0-9-]+)', path)
        picture = cover and covers.picture_file(cover[1])
        if picture:
            with open(picture, 'rb') as f:  # the page adds ?<time> to the address, so it may keep it
                return self.answer(200, f.read(), 'image/png' if picture.endswith('.png') else 'image/jpeg',
                                   'max-age=31536000')
        self.answer(404, {})

    def do_POST(self):
        # a page from another site cannot send this header, so it cannot start or end games
        if self.path in ('/cd/came', '/cd/left'):  # from on-connect and on-disconnect
            getattr(self.player, self.path[4:])()
            return self.answer(200, {})
        if not self.headers.get('X-CD-Skuffen'):
            return self.answer(403, {})
        try:
            sent = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or '{}')
            who, slug = str(sent.get('who', '')), str(sent.get('slug', ''))
        except (ValueError, AttributeError):
            return self.answer(400, {})
        if self.path.startswith('/cd/play/'):
            slug = self.path[9:]
        game = self.menu.games.get(slug)
        if not players.exists(who) or slug and not game:
            return self.answer(404, {})
        if self.path == '/cd/stop':
            self.player.stop()
        elif self.path in ('/cd/pause', '/cd/resume'):
            if not getattr(self.player, self.path[4:])():
                return self.answer(409, {})
        elif self.path == '/cd/players/add':
            new = players.add(sent.get('name', ''))
            return self.answer(200 if new else 409, dict(id=new))
        elif self.path == '/cd/players/remove' and who:
            if self.player.state['who'] == who:  # playing, or on pause
                return self.answer(409, {})
            players.remove(who)
        elif not game:
            return self.answer(404, {})
        elif self.path.startswith('/cd/play/'):
            if not self.player.play(game, who):
                return self.answer(409, {})
        elif self.path == '/cd/favourite':
            players.favourite(who, slug, bool(sent.get('on')))
        elif self.path == '/cd/restore':
            busy = self.player.state  # not while the game's files are in use, by any player
            if busy['slug'] == slug or not saves.restore(slug, who, str(sent.get('time')), game['disc'], game['iso']):
                return self.answer(409, {})
        else:
            return self.answer(404, {})
        self.answer(200, {})


if __name__ == '__main__':
    stage = Stage()
    Handler.player = player.Player(stage)
    Handler.menu = Menu(Handler.player)
    server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    for work in (server.serve_forever, Handler.menu.load):
        threading.Thread(target=work, daemon=True).start()
    stage.root.mainloop()
