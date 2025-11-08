# server_4.py
import socketserver
import threading

DELIM = b"\0"

rooms: dict[str, set] = {}                 # room_id -> set of sockets
room_names: dict[str, str] = {}            # room_id -> room_name
members: dict[object, tuple[str, str]] = {}# socket -> (room_id, chatter_name)
lock = threading.Lock()

HELP_TEXT = (
    "Commands:\n"
    "  `help`: Show usage of all commands.\n"
    "  `start <chatroom_id> <chatroom_name>`: Start a new chat room with the given ID and name.\n"
    "  `list`: List all active chat rooms with room names, IDs, and members (name@IP:port).\n"
    "  `join <chatroom_id> <chatter_name>`: Join the specified chat room.\n"
    "  `who`: List members in your current chat room.\n"
    "  `quit`: Leave the current chat room (stay connected).\n"
    "  `exit`: Exit the client program completely.\n"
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

    def process_command_or_message(self, line: str):
        # --- strict backtick enforcement ---
        if line.startswith("`"):
            line = line[1:].strip()
        elif any(line.startswith(cmd) for cmd in ("help", "start", "join", "list", "who", "quit", "exit")):
            self._send("Invalid command format. Commands must start with a backtick (`).")
            return

        # ---- command handling ----
        if line == "help":
            self._send(HELP_TEXT)
            return

        if line.startswith("start "):
            parts = line.split(maxsplit=2)
            if len(parts) < 3:
                self._send("Usage: `start <chatroom_id> <chatroom_name>`")
                return
            room_id, room_name = parts[1], parts[2]
            with lock:
                if room_id in room_names:
                    self._send(f"Room '{room_id}' already exists.")
                    return
                room_names[room_id] = room_name
                rooms.setdefault(room_id, set())
            print(f"[create] Room {room_id} ({room_name}) created by {self.client_address}")
            self._send(f"Created room {room_id} ({room_name})")
            return

        if line.startswith("join "):
            parts = line.split()
            if len(parts) < 3:
                self._send("Usage: `join <chatroom_id> <chatter_name>`")
                return
            room_id = parts[1]
            name = " ".join(parts[2:])

            # ✅ Feature 3: block joining a second room without quitting first
            current_room, _ = self._get_membership()
            if current_room:
                self._send("You must `quit` the current chat room before joining another.")
                return

            self._join_room(room_id, name)
            return

        if line == "list":
            # ✅ Feature 1: show room names with member details
            with lock:
                if not rooms:
                    self._send("No active chat rooms.")
                    return
                lines = []
                for rid in sorted(rooms.keys(), key=lambda x: str(x)):
                    rname = room_names.get(rid, "(unnamed)")
                    members_info = []
                    for sock in rooms[rid]:
                        if sock in members:
                            _, uname = members[sock]
                            ip, port = sock.getpeername()
                            members_info.append(f"{uname}@({ip}, {port})")
                    member_text = ", ".join(members_info) if members_info else "(no members)"
                    lines.append(f"{rname}@{rid}: {member_text}")
                self._send("Active rooms:\n" + "\n".join(lines))
            return

        if line == "who":
            room_id, _ = self._get_membership()
            if not room_id:
                self._send("You are not in any room. Use: `join <chatroom_id> <chatter_name>`")
                return
            with lock:
                names = [
                    members.get(sock, ("", ""))[1]
                    for sock in rooms.get(room_id, set())
                    if sock in members
                ]
            rname = room_names.get(room_id, "(unnamed)")
            self._send(f"Members in room {room_id} ({rname}): " + (", ".join(sorted(names)) if names else "(none)"))
            return

        # ✅ Feature 2: differentiate quit vs exit
        if line == "quit":
            room_id, name = self._get_membership()
            if not room_id:
                self._send("You are not in any chat room.")
                return
            print(f"[quit] {name} left room {room_id}")
            self._leave_room_silent()
            self._send(f"You left room {room_id}. You can `join` another or `exit` to leave.")
            return

        if line == "exit":
            self._send("Goodbye!")
            try:
                self.request.shutdown(1)
            except OSError:
                pass
            return

        # ---- chat message ----
        room_id, name = self._get_membership()
        if not room_id:
            self._send("You are not in any room. Use: `join <chatroom_id> <chatter_name>`")
            return
        print(f"Received message from {self.client_address}: {line}")
        self._broadcast(room_id, f"{name}: {line}", exclude_self=True)

    # --- helper methods ---
    def _send(self, msg: str):
        try:
            self.request.sendall((msg + "\0").encode())
        except OSError:
            pass

    def _get_membership(self):
        with lock:
            return members.get(self.request, (None, None))

    def _join_room(self, room_id: str, name: str):
        with lock:
            if room_id not in room_names or room_id not in rooms:
                self._send(f"Room '{room_id}' does not exist. Use: `start <chatroom_id> <chatroom_name>`")
                return
        self._leave_room_silent()
        with lock:
            rooms[room_id].add(self.request)
            members[self.request] = (room_id, name)
        print(f"[join] {name} joined room {room_id}")
        self._send(f"Joined room '{room_id}' ({room_names.get(room_id)}) as '{name}'")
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
                        room_names.pop(room_id, None)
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
        print(f"ChatServer (Task 4 – enhanced management) listening at ({host}, {port})")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[~] Server stopped by user.")

