import socketserver
import threading
import sys

DELIM = b"\0"

class ChatHandler(socketserver.BaseRequestHandler):
    def handle(self):
        addr = self.client_address
        print(f"[+] Connection from {addr} (thread={threading.current_thread().name})")
        buf = b""
        try:
            while True:
                chunk = self.request.recv(1024)
                if not chunk:
                    print(f"[-] Client {addr} closed")
                    break
                buf += chunk
                while DELIM in buf:
                    msg, buf = buf.split(DELIM, 1)
                    text = msg.decode(errors="ignore")
                    print(f"Received from {addr}: {text}")
                    self.request.sendall(b"Message received" + DELIM)
        except ConnectionResetError:
            print(f"[!] Connection reset by {addr}")

class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

if __name__ == "__main__":
    host, port = "0.0.0.0", 9999
    with ThreadedTCPServer((host, port), ChatHandler) as server:
        print(f"ChatServer (threaded) listening at ({host}, {port})")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[~] Server stopped by user.")
