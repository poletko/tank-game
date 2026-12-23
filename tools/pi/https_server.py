#!/usr/bin/env python3
"""Serve a folder over https: https_server.py FOLDER PORT CERTIFICATE KEY

Safari runs pages from plain http addresses without its fast compiler, which makes the game about ten times slower.
"""
import functools
import http.server
import ssl
import sys


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'       # one connection for many files, as setting up a secure one takes time
    timeout = 30
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      '.wasm': 'application/wasm', '.js': 'text/javascript', '.mp3': 'audio/mpeg'}

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):      # a browser that goes away is no error
            super().handle_error(request, client_address)


if __name__ == '__main__':
    folder, port, certificate, key = sys.argv[1:]
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    server = Server(('', int(port)), functools.partial(Handler, directory=folder))
    # the handshake happens in the thread of each visitor, so that one that says nothing can't hold up the others
    server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
    server.serve_forever()
