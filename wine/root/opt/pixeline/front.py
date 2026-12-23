"""Answers on the container's one port, for both http and https, and shares it between two servers:
/cd/ is the menu's (launcher.py), all the rest is Selkies'.

Safari tries http first when an address is typed without https://; that is sent to the https address.
Behind a proxy that does the https itself, set HTTP_PORT: there the same pages are answered on http."""
import asyncio
import os
import re
import socket
import ssl

PORT = 3001
SELKIES, MENU = int(os.environ.get('CUSTOM_PORT') or 3000), 3002
PRIVATE = (b'/cd/came', b'/cd/left')  # only for on-connect and on-disconnect
GONE = (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError)


def answer(status, *headers):
    return b'\r\n'.join([b'HTTP/1.1 ' + status, *headers, b'Cache-Control: no-store', b'Content-Length: 0',
                         b'Connection: close', b'', b''])


def redirect(request):
    """The answer to an http request: the same address with https."""
    path = re.match(rb'[A-Z]+ (/[!-~]*) HTTP/1', request)
    host = re.search(rb'\r\nHost:[ \t]*([\w.:\[\]-]+)[ \t]*\r\n', request, re.I)
    if not path or not host:
        return answer(b'400 Bad Request')
    # 302 and no-store, so a browser does not remember it if the address is used for something else
    return answer(b'302 Found', b'Location: https://' + host[1] + path[1])


def header(head, name):
    found = re.search(rb'\r\n' + name + rb':[ \t]*([^\r\n]*)', head, re.I)
    return found[1] if found else b''


def foreign(head):
    """Is this from a page on another site? Browsers say in Origin which site a page is from, and let
    any page open a WebSocket to any address, so without this one could watch and play the games.
    A proxy that changes Host puts the page's own in X-Forwarded-Host."""
    origin = header(head, b'Origin').strip().lower()
    hosts = {header(head, name).strip().lower() for name in (b'Host', b'X-Forwarded-Host')} - {b''}
    return bool(origin) and origin.partition(b'://')[2] not in hosts


async def pump(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()


async def serve(reader, writer):
    """One connection from a browser: any number of requests for the menu, then at most one for Selkies."""
    behind = None
    try:
        while True:
            head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 75)
            if foreign(head):
                writer.write(answer(b'403 Forbidden'))
                return await writer.drain()
            path = head.split(b' ', 2)[1].split(b'?')[0] if head.count(b' ') > 1 else b''
            if not path.startswith(b'/cd/'):
                break
            size = int(header(head, b'Content-Length') or 0)
            if path in PRIVATE or not 0 <= size <= 4096 or header(head, b'Transfer-Encoding'):
                writer.write(answer(b'403 Forbidden'))
                return await writer.drain()
            body = await asyncio.wait_for(reader.readexactly(size), 10)
            from_menu, to_menu = await asyncio.open_connection('127.0.0.1', MENU)
            try:
                to_menu.write(head + body)
                reply = await asyncio.wait_for(from_menu.readuntil(b'\r\n\r\n'), 30)
                writer.write(reply + await from_menu.readexactly(int(header(reply, b'Content-Length') or 0)))
                await writer.drain()
            finally:
                to_menu.close()
        if not header(head, b'Upgrade'):  # a later request on this connection may be for the menu
            head = re.sub(rb'\r\nConnection:[^\r\n]*', b'', head, flags=re.I)
            head = head[:-2] + b'Connection: close\r\n\r\n'
        from_behind, behind = await asyncio.open_connection('127.0.0.1', SELKIES)
        behind.write(head)
        both = [asyncio.ensure_future(pump(reader, behind)), asyncio.ensure_future(pump(from_behind, writer))]
        try:
            await asyncio.wait(both, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for one in both:
                one.cancel()
            await asyncio.gather(*both, return_exceptions=True)
    except ConnectionRefusedError:  # the menu or Selkies is still starting
        writer.write(answer(b'503 Service Unavailable'))
    except (*GONE, ValueError):
        pass
    finally:
        for one in (writer, behind):
            if one:
                one.close()


async def plain(reader, writer):
    try:
        writer.write(redirect(await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 10)))
        await writer.drain()
    except GONE:
        pass
    finally:
        writer.close()


async def accept(sock, context):
    """Look at the first byte without taking it: 0x16 begins every TLS connection."""
    loop, ready = asyncio.get_running_loop(), asyncio.Event()
    try:
        loop.add_reader(sock, ready.set)
        try:
            await asyncio.wait_for(ready.wait(), 30)
        finally:
            loop.remove_reader(sock)
        secure = sock.recv(1, socket.MSG_PEEK) == b'\x16'
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader, serve if secure else plain)
        await loop.connect_accepted_socket(lambda: protocol, sock, ssl=context if secure else None)
    except (OSError, asyncio.TimeoutError):
        sock.close()


async def main():
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    while True:
        try:
            context.load_cert_chain('/config/ssl/cert.pem', '/config/ssl/cert.key')
            break
        except (OSError, ssl.SSLError):  # without HOST_IP Selkies makes one as it starts
            await asyncio.sleep(1)
    if os.environ.get('HTTP_PORT'):
        await asyncio.start_server(serve, None, int(os.environ['HTTP_PORT']))
    listener = socket.create_server(('', PORT), family=socket.AF_INET6, dualstack_ipv6=True) \
        if socket.has_dualstack_ipv6() else socket.create_server(('', PORT))
    listener.setblocking(False)
    loop, busy = asyncio.get_running_loop(), set()
    while True:
        sock, _ = await loop.sock_accept(listener)
        sock.setblocking(False)
        task = loop.create_task(accept(sock, context))
        busy.add(task)
        task.add_done_callback(busy.discard)


if __name__ == '__main__':
    asyncio.run(main())
