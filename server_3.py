# server_3.py
import socketserver
import threading

DELIM = b"\0"

# room_id -> set of sockets
rooms: dict[str, set] = {}
# socket -> (room_id, chatter_name)
members: dict[object, tuple[str, str]] = {}
lock = threading.Lock()

HELP_TEXT = (
    "Commands:\n"
    "  `help`: Show usage of all commands.\n"
    "  `join <room-id> <name>`: Join or create a room with your chat name (e.g., `join 1 alice`).\n"
    "  `list`: List all active rooms.\n"
    "  `who`: List members in your current room.\n"
    "  `quit` or `exit`: Leave and close the client.\n"
)

class ChatHandler(socketserver.BaseRequestHandler):
    def handle(self):
        addr = self.client_address
        print(f"[+] Connection from {addr}")
        self._send("Welcome to ChatServer.\nType `help` to see commands.")
        buf = b""
        try:
            while True:
                data = self.request.recv(1024)
                if not data:
                    break
                buf += data
                while DELIM in buf:
                    raw, buf = buf.split(DELIM, 1)
                    text = raw.decode(errors="ignore").strip()
                    if not text:
                        continue
                    self.process_command_or_message(text)
        finally:
            self._leave_room_silent()
            print(f"[-] Client {addr} disconnected")

    # ---- helpers ----
    def process_command_or_message(self, line: str):
        # --- enforce backtick at start for commands ---
        if line.startswith("`"):
            line = line[1:].strip()  # remove backtick
        elif any(line.startswith(cmd) for cmd in ("help", "join", "list", "who", "quit", "exit")):
            # typed command without backtick → invalid
            self._send("Invalid command format. Commands must start with a backtick (`).")
            return

        # --- command processing begins ---
        if line == "help":
            self._send(HELP_TEXT)
            return

        if line.startswith("join "):
            parts = line.split()
            if len(parts) < 3:
                self._send("Usage: `join <room-id> <name>`")
                return
            room_id = parts[1]
            name = " ".join(parts[2:])
            self._join_room(room_id, name)
            return

        if line == "list":
            with lock:
                if not rooms:
                    self._send("No active rooms.")
                else:
                    self._send("Active rooms: " + ", ".join(sorted(rooms.keys())))
            return

        if line == "who":
            room, _ = self._get_membership()
            if not room:
                self._send("You are not in any room. Use: `join <room-id> <name>`")
                return
            with lock:
                names = [
                    members.get(sock, ("", ""))[1]
                    for sock in rooms.get(room, set())
                    if sock in members
                ]
            self._send(f"Members in room {room}: " + (", ".join(sorted(names)) if names else "(none)"))
            return

        # ✅ quit and exit must also start with backtick
        if line in ("`quit", "`exit"):
            # remove the backtick
            line = line[1:]
            self._send("Goodbye!")
            try:
                self.request.shutdown(1)
            except OSError:
                pass
            return


        # Otherwise it's a chat message → must be in a room.
        room, name = self._get_membership()
        if not room:
            self._send("You are not in any room. Use: `join <room-id> <name>`")
            return
        print(f"Received message from {self.client_address}: {line}")
        self._broadcast(room, f"{name}: {line}", exclude_self=True)


    def _send(self, msg: str):
        try:
            self.request.sendall((msg + "\0").encode())
        except OSError:
            pass

    def _get_membership(self):
        with lock:
            return members.get(self.request, (None, None))

    def _join_room(self, room_id: str, name: str):
        self._leave_room_silent()
        with lock:
            rooms.setdefault(room_id, set()).add(self.request)
            members[self.request] = (room_id, name)

        print(f"[join] {name} joined room {room_id}")
        self._send(f"Joined room '{room_id}' as '{name}'")
        self._broadcast(room_id, f"* {name} joined the room *", exclude_self=True)

    def _leave_room_silent(self):
        with lock:
            if self.request in members:
                room_id, name = members.pop(self.request)
                group = rooms.get(room_id)
                if group and self.request in group:
                    group.remove(self.request)
                    if not group:
                        del rooms[room_id]
                for sock in list(rooms.get(room_id, set())):
                    try:
                        sock.sendall((f"* {name} left the room *\0").encode())
                    except OSError:
                        pass

    def _broadcast(self, room_id: str, msg: str, exclude_self: bool = False):
        with lock:
            for sock in rooms.get(room_id, set()):
                if exclude_self and sock is self.request:
                    continue
                try:
                    sock.sendall((msg + "\0").encode())
                    print(f"Send to {sock.getpeername()}: {msg}")
                except OSError:
                    pass


class ThreadedServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    host, port = "0.0.0.0", 9999
    with ThreadedServer((host, port), ChatHandler) as server:
        print(f"ChatServer (Task 3 – rooms) listening at ({host}, {port})")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[~] Server stopped by user.")

