import socket
import threading
import sys
import time

# --- Room Class ---
class Room:
    """Represents a single chat room."""
    def __init__(self, room_name):
        self.room_name = room_name
        self.clients = [] # List of Client objects
        self.lock = threading.Lock()

    def add_client(self, client):
        """Add a client to the room."""
        with self.lock:
            self.clients.append(client)

    def remove_client(self, client):
        """Remove a client from the room."""
        with self.lock:
            if client in self.clients:
                self.clients.remove(client)

    def broadcast(self, message, exclude_client=None):
        """Send a message to all clients in the room, except the one to exclude."""
        with self.lock:
            for client in self.clients:
                if client != exclude_client:
                    try:
                        client.socket.send(message.encode('utf-8'))
                    except socket.error:
                        # Handle broken pipe, client might have disconnected
                        pass

# --- Client Class ---
class Client:
    """Represents a single connected client."""
    def __init__(self, socket, address):
        self.socket = socket
        self.address = address
        self.name = None
        self.room = None # Room object

# --- Server Class ---
class ChatServer:
    """The main chat server."""
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.rooms = {} # key: room_id (str), value: Room object
        self.clients = {} # key: address (tuple), value: Client object
        self.shutdown_flag = threading.Event()
        self.lock = threading.Lock() # To protect clients and rooms dicts

    def log_send(self, client_addr, message):
        """Logs messages sent to clients, matching sample output."""
        # Log only the first line of multi-line messages (like `list`)
        first_line = message.splitlines()[0]
        print(f"Send to {client_addr}: {first_line}")

    def send_to_client(self, client, message):
        """Sends a message to a specific client and logs it."""
        try:
            client.socket.send(message.encode('utf-8'))
            self.log_send(client.address, message)
        except socket.error as e:
            print(f"Error sending to {client.address}: {e}")

    def run(self):
        """Binds, listens, and accepts new connections."""
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        # Set a timeout so the accept() call doesn't block forever
        self.server_socket.settimeout(1.0) 
        print(f"System: ChatServer is listening at ({self.host}, {self.port})...")

        try:
            while not self.shutdown_flag.is_set():
                try:
                    # Accept new connection
                    conn, addr = self.server_socket.accept()
                    
                    print(f"System: new connection from {addr}")
                    
                    # Create and store client object
                    client = Client(conn, addr)
                    with self.lock:
                        self.clients[addr] = client
                    
                    # Start a new thread to handle this client
                    handler_thread = threading.Thread(target=self.client_handler_thread, args=(client,))
                    handler_thread.daemon = True
                    handler_thread.start()

                except socket.timeout:
                    # This is expected, just loop again to check shutdown_flag
                    continue
                except socket.error:
                    if self.shutdown_flag.is_set():
                        break # Server is shutting down
                    else:
                        print(f"Socket error in main loop: {e}")
                        break # Unexpected error
        finally:
            print("System: Shutting down server...")
            self.server_socket.close()

    def client_handler_thread(self, client):
        """Handles all communication from a single client."""
        try:
            while not self.shutdown_flag.is_set():
                message = client.socket.recv(4096).decode('utf-8').strip()
                
                if not message:
                    break # Client disconnected
                
                print(f"Received message from {client.address}: {message}")
                
                # --- Client Command Handling ---
                if message.startswith('`'):
                    parts = message[1:].split()
                    command = parts[0].lower()
                    args = parts[1:]

                    if command == 'join':
                        if len(args) != 2:
                            self.send_to_client(client, "Server: Usage: `join <room_id> <name>")
                            continue
                        
                        room_id, name = args[0], args[1]
                        
                        if room_id not in self.rooms:
                            self.send_to_client(client, f"Server: Room {room_id} does not exist.")
                            continue
                        
                        room = self.rooms[room_id]
                        
                        # If client is already in a room, leave it first
                        if client.room:
                            client.room.remove_client(client)
                            client.room.broadcast(f"{client.name}: left the room.")
                        
                        # Set name and join new room
                        client.name = name
                        client.room = room
                        room.add_client(client)
                        
                        self.send_to_client(client, f"You join @chatroom {room_id}")
                        room.broadcast(f"{client.name}: joined us @chatroom {room_id}.", exclude_client=client)

                    elif command == 'list':
                        if not self.rooms:
                            self.send_to_client(client, "No room exists!")
                        else:
                            response = ""
                            for room_id, room in self.rooms.items():
                                if not room.clients:
                                    response += f"{room.room_name}@{room_id}: no chatters!\n"
                                else:
                                    client_list = " ".join([f"{c.name}@{c.address}" for c in room.clients])
                                    response += f"{room.room_name}@{room_id}: {client_list}\n"
                            self.send_to_client(client, f"\n{response.strip()} \n") # Match sample output format
                    
                    else:
                        self.send_to_client(client, f"Server: Unknown command '{command}'.")
                
                # --- Chat Message Handling ---
                elif client.room:
                    broadcast_msg = f"{client.name}: {message}"
                    client.room.broadcast(broadcast_msg, exclude_client=client)
                
                else:
                    self.send_to_client(client, "Server: You are not in a room. Use `join <room_id> <name>`.")

        except (socket.error, ConnectionResetError):
            # Client disconnected unexpectedly
            pass
        finally:
            # --- Client Cleanup ---
            if client.room:
                client.room.remove_client(client)
                client.room.broadcast(f"{client.name}: has left the chat.", exclude_client=client)
            
            with self.lock:
                if client.address in self.clients:
                    del self.clients[client.address]
            
            client.socket.close()
            # print(f"System: Connection closed from {client.address}") # Optional: for debugging

    # --- Server Console Methods ---

    def start_room(self, room_id, room_name):
        """Starts a new chat room."""
        with self.lock:
            if room_id in self.rooms:
                print(f"Administrator: Chatroom {room_id} exists!")
            else:
                self.rooms[room_id] = Room(room_name) 
                print(f"Administrator: Chatroom {room_id} started!")

    def end_room(self, room_id):
        """Closes a chat room and removes all clients."""
        with self.lock:
            if room_id not in self.rooms:
                print(f"Administrator: Chatroom {room_id} does not exist.")
                return
            
            room = self.rooms[room_id]
        
        # Broadcast closing message
        room.broadcast("Administrator: chatroom is being closed by the Administrator.")
        
        # Safely remove all clients from the room
        clients_to_remove = list(room.clients)
        for client in clients_to_remove:
            room.remove_client(client)
            client.room = None # Reset client's state

        # Delete the room from the server
        with self.lock:
            del self.rooms[room_id]
        print(f"Administrator: chatroom {room_id} closed.")

    def kick_user(self, chatter_name, room_id):
        """Kicks a user by name from a specified room."""
        with self.lock:
            if room_id not in self.rooms:
                print(f"Administrator: Chatroom {room_id} does not exist.")
                return
            room = self.rooms[room_id]

        client_to_kick = None
        for client in room.clients:
            if client.name == chatter_name:
                client_to_kick = client
                break
            
        if client_to_kick:
            # 1. Send kick message to the kicked client
            kick_msg = f"Server: You were kicked out from chatroom {room.room_name}@{room_id} by the Administrator!"
            self.send_to_client(client_to_kick, kick_msg)
            
            # 2. Broadcast to everyone else in the room
            broadcast_msg = f"Administrator: {chatter_name} was kicked out."
            room.broadcast(broadcast_msg, exclude_client=client_to_kick)
            
            # 3. Remove the client from the room
            room.remove_client(client_to_kick)
            client_to_kick.room = None # Reset client's room state
            
            print(f"Administrator: {chatter_name} was kicked from chatroom {room_id}.")
        else:
            print(f"Administrator: {chatter_name} not found in chatroom {room_id}.")

    def shutdown(self):
        """Initiates the server shutdown sequence."""
        if self.shutdown_flag.is_set():
            return 
        self.shutdown_flag.set()
        
        # Broadcast shutdown to all clients
        with self.lock:
            all_clients_list = list(self.clients.values())
        
        for client in all_clients_list:
            try:
                client.socket.send("Administrator: Chatserver is going to shutdown...".encode('utf-8'))
                client.socket.close()
            except socket.error:
                pass # Socket might already be closed
        
        # Close the main server socket (will unblock .accept())
        self.server_socket.close()

# --- Server Console Function ---
def server_console(server):
    """Manages the server-side administrative console."""
    try:
        while not server.shutdown_flag.is_set():
            print("Chat administration:>", end=" ", flush=True)
            try:
                raw_command = input().strip()
            except EOFError:
                break # Ctrl+D

            if not raw_command:
                continue

            if not raw_command.startswith('`'):
                print("Unknown commands.")
                continue
                
            parts = raw_command[1:].split()
            if not parts:
                print("Unknown commands.")
                continue
                
            command = parts[0].lower()
            args = parts[1:]

            try:
                if command == 'help':
                    print("`help`: Show usage of all commands.")
                    print("`list`: List all chat rooms and the chatters in each.")
                    print("`end <chatroom_id>`: Withdraw all chatters from the specified chat room and then end the room.")
                    print("`start <chatroom_id> <chatroom_name>`: Start a new chat room with the given ID and name.")
                    print("`kick <chatter_name> <chatroom_id>`: Kick the specified chatter out of the given chat room.")
                    print("`quit`:  Clean all chat rooms and end all chatter connections. Quit the server.")

                elif command == 'list':
                    if not server.rooms:
                        print("Administrator: No chatroom exists!")
                    else:
                        print() # Added for matching output format
                        for room_id, room in server.rooms.items():
                            with room.lock: # Ensure thread-safety while iterating
                                if not room.clients:
                                    print(f"Administrator: {room.room_name}@{room_id}: no chatters!")
                                else:
                                    client_list = " ".join([f"{client.name}@{client.address}" for client in room.clients])
                                    print(f"Administrator: {room.room_name}@{room_id}: {client_list}")
                        print() # Added for matching output format

                elif command == 'start':
                    if len(args) != 2:
                        print("Usage: `start <chatroom_id> <chatroom_name>")
                    else:
                        server.start_room(args[0], args[1])

                elif command == 'end':
                    if len(args) != 1:
                        print("Usage: `end <room_id>")
                    else:
                        server.end_room(args[0])
                
                elif command == 'kick':
                    if len(args) != 2:
                        print("Usage: `kick <chatter_name> <room_id>")
                    else:
                        server.kick_user(args[0], args[1])

                elif command == 'quit':
                    print("Administrator: notify clients about shutting down server...")
                    server.shutdown()
                    print("Administrator: Shutting down server console...")
                    break 

                else:
                    print("Unknown commands.")
                    
            except Exception as e:
                print(f"Error processing command: {e}")
                
    except KeyboardInterrupt:
        pass # Will be handled by main
    
    print("System: please terminate the console")


# --- Main Execution ---
if __name__ == "__main__":
    HOST = 'localhost'
    PORT = 9999
    
    server = ChatServer(HOST, PORT)
    
    console_thread = threading.Thread(target=server_console, args=(server,))
    console_thread.daemon = True # Allow main thread to exit
    console_thread.start()
    
    try:
        server.run()
    except KeyboardInterrupt:
        print("\nAdministrator: Ctrl+C detected. Shutting down...")
        server.shutdown()
    
    # Wait for console to finish (it will exit on its own)
    console_thread.join(timeout=2.0)
    print("Server has shut down.")
