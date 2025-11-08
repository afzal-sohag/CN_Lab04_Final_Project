import socketserver

DELIM = b"\0"

class SimpleTCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        print(f"Connection from {self.client_address}")
        buf = b""
        while True:
            chunk = self.request.recv(1024)
            if not chunk:
                break
            buf += chunk
            while DELIM in buf:
                msg, buf = buf.split(DELIM, 1)
                text = msg.decode(errors="ignore")
                print(f"Received: {text}")
                self.request.sendall(b"Message received\0")

if __name__ == "__main__":
    with socketserver.TCPServer(("0.0.0.0", 9999), SimpleTCPHandler) as server:
        print("ChatServer is listening at (0.0.0.0, 9999)")
        server.serve_forever()
