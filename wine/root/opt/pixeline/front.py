"""Answers on the container's one port, for both http and https.

Safari tries http first when an address is typed without https://, and Selkies' https port then gives
an answer it cannot read. Here https is passed on untouched, and http is sent to the https address.
"""
import asyncio
import os
import re

PORT = 3001
BEHIND = int(os.environ.get('CUSTOM_HTTPS_PORT') or 3443)


def redirect(request):
    """The answer to an http request: the same address with https."""
    path = re.match(rb'[A-Z]+ (/[!-~]*) HTTP/1', request)
    host = re.search(rb'\r\nHost:[ \t]*([\w.:\[\]-]+)[ \t]*\r\n', request, re.I)
    if not path or not host:
        return b'HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'
    # 302 and no-store, so a browser does not remember it if the address is used for something else
    return (b'HTTP/1.1 302 Found\r\nLocation: https://' + host[1] + path[1] +
            b'\r\nCache-Control: no-store\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')


async def pump(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()
    if writer.can_write_eof():
        writer.write_eof()


async def serve(reader, writer):
    behind = None
    try:
        first = await asyncio.wait_for(reader.read(1), 30)
        if not first:
            return
        if first != b'\x16':  # the first byte of every TLS connection
            rest = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 10)
            writer.write(redirect(first + rest))
            await writer.drain()
            return
        from_behind, behind = await asyncio.open_connection('127.0.0.1', BEHIND)
        behind.write(first)
        both = [asyncio.ensure_future(pump(reader, behind)), asyncio.ensure_future(pump(from_behind, writer))]
        try:
            await asyncio.gather(*both)
        finally:
            for one in both:
                one.cancel()
    except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
        pass
    finally:
        for one in (writer, behind):
            if one:
                one.close()


async def main():
    server = await asyncio.start_server(serve, None, PORT)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
