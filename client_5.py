import socket
import threading
import sys
import time

class ChatClient:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.shutdown_flag = threading.Event()
        self.prompt = "😄 :> "

    def connect(self):
        """Connects to the server."""
        try:
            self.client_socket.connect((self.host, self.port))
            # print(f"Connected to server at {self.host}:{self.port}")
        except socket.error as e:
            print(f"Failed to connect: {e}")
            sys.exit(1)

    def start(self):
        """Starts the send and receive threads."""
        receive_thread = threading.Thread(target=self.receive_thread)
        receive_thread.daemon = True
        receive_thread.start()

        send_thread = threading.Thread(target=self.send_thread)
        send_thread.daemon = True
        send_thread.start()

        # Wait for either thread to signal shutdown
        try:
            while not self.shutdown_flag.is_set():
                time.sleep(0.1)
        except KeyboardInterrupt:
            self.shutdown_flag.set()
        
        print("quitting...")
        self.client_socket.close()

    def receive_thread(self):
        """Receives messages from the server and prints them."""
        while not self.shutdown_flag.is_set():
            try:
                message = self.client_socket.recv(4096).decode('utf-8')
                if not message:
                    # Server closed connection
                    if not self.shutdown_flag.is_set():
                        # Use \r to clear the line and print on top of the prompt
                        print(f"\r{' ' * 50}\rAdministrator: Chatserver is going to shutdown...")
                    break
                
                # Erase current input line, print message, and reprint prompt
                print(f"\r{' ' * 50}\r{message.strip()}\n{self.prompt}", end="", flush=True)

            except (socket.error, ConnectionResetError):
                if not self.shutdown_flag.is_set():
                    print(f"\r{' ' * 50}\rServer disconnected unexpectedly.")
                break
        
        self.shutdown_flag.set() # Signal send_thread to stop

    def send_thread(self):
        """Reads user input and sends it to the server."""
        try:
            while not self.shutdown_flag.is_set():
                try:
                    # This blocks, waiting for user input
                    message = input(self.prompt).strip()
                    
                    if self.shutdown_flag.is_set():
                        break # Received shutdown signal while waiting for input
                        
                    if message == '`exit':
                        break # User wants to quit
                    
                    if message:
                        self.client_socket.send(message.encode('utf-8'))
                        
                except EOFError: # Ctrl+D
                    break
                
        except (socket.error, OSError):
            if not self.shutdown_flag.is_set():
                print("Connection lost.")
        finally:
            self.shutdown_flag.set() # Signal receive_thread to stop

# --- Main Execution ---
if __name__ == "__main__":
    HOST = 'localhost'
    PORT = 9999
    
    client = ChatClient(HOST, PORT)
    client.connect()
    client.start()
