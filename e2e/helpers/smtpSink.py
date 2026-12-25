"""Minimal local SMTP sink for isolated Playwright E2E email workflows."""

from __future__ import annotations

import argparse
import signal
import socketserver
import sys


class _SmtpSinkHandler(socketserver.StreamRequestHandler):
    """Handle standard Python smtplib EHLO/AUTH/MAIL/RCPT/DATA/QUIT conversations."""

    def handle(self) -> None:
        self.wfile.write(b"220 localhost ESMTP Sink Ready\r\n")
        self.wfile.flush()
        in_data = False

        while True:
            raw = self.rfile.readline(65536)
            if not raw:
                break

            if in_data:
                if raw in (b".\r\n", b".\n"):
                    in_data = False
                    self.wfile.write(b"250 2.0.0 Queued in E2E sink\r\n")
                    self.wfile.flush()
                continue

            line = raw.decode("utf-8", errors="replace").strip()
            upper = line.upper()

            if upper.startswith("EHLO"):
                self.wfile.write(b"250-localhost\r\n250 AUTH PLAIN LOGIN\r\n")
            elif upper.startswith("HELO"):
                self.wfile.write(b"250 localhost\r\n")
            elif upper.startswith("AUTH"):
                parts = line.split()
                method = parts[1].upper() if len(parts) > 1 else ""
                if method == "PLAIN":
                    if len(parts) < 3:
                        self.wfile.write(b"334 \r\n")
                        self.wfile.flush()
                        self.rfile.readline(8192)
                    self.wfile.write(b"235 2.7.0 Authentication successful\r\n")
                elif method == "LOGIN":
                    self.wfile.write(b"334 VXNlcm5hbWU6\r\n")
                    self.wfile.flush()
                    self.rfile.readline(8192)
                    self.wfile.write(b"334 UGFzc3dvcmQ6\r\n")
                    self.wfile.flush()
                    self.rfile.readline(8192)
                    self.wfile.write(b"235 2.7.0 Authentication successful\r\n")
                else:
                    self.wfile.write(b"235 2.7.0 Authentication successful\r\n")
            elif upper.startswith("MAIL FROM:") or upper.startswith("RCPT TO:") or upper in {"NOOP", "RSET"}:
                self.wfile.write(b"250 2.0.0 OK\r\n")
            elif upper == "DATA":
                in_data = True
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
            elif upper == "QUIT":
                self.wfile.write(b"221 2.0.0 Bye\r\n")
                self.wfile.flush()
                break
            else:
                self.wfile.write(b"250 2.0.0 OK\r\n")

            self.wfile.flush()


class _ThreadingSmtpServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    parser = argparse.ArgumentParser(description="Local non-networked E2E SMTP sink.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1025)
    args = parser.parse_args()

    server = _ThreadingSmtpServer((args.host, args.port), _SmtpSinkHandler)

    def _shutdown(_signum: int, _frame: object) -> None:
        server.shutdown()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
