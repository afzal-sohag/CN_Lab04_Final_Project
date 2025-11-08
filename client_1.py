import socket

DELIM = b"\0"

def client_program(host="127.0.0.1", port=9999):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))
    try:
        while True:
            msg = input("😄:> ")
            s.sendall(msg.encode() + DELIM)
            buf = b""
            while DELIM not in buf:
                chunk = s.recv(1024)
                if not chunk:
                    print("Server closed connection.")
                    return
                buf += chunk
            reply, _ = buf.split(DELIM, 1)
            print("Server says:", reply.decode(errors="ignore"))
    finally:
        s.close()

if __name__ == "__main__":
    client_program()
