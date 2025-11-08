# client_3.py
import socket
import threading

DELIM = b"\0"

def receiver(sock):
    buf = b""
    try:
        while True:
            data = sock.recv(1024)
            if not data:
                print("[~] Server closed connection.")
                break
            buf += data
            while DELIM in buf:
                raw, buf = buf.split(DELIM, 1)
                print(raw.decode(errors="ignore"))
    except OSError:
        pass

def main(host="127.0.0.1", port=9999):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))

    t = threading.Thread(target=receiver, args=(s,), daemon=True)
    t.start()

    try:
        while True:
            cmd = input("😄:> ").strip()
            if not cmd:
                continue
            s.sendall(cmd.encode() + DELIM)
            if cmd in ("`quit", "`exit"):
                break

    except KeyboardInterrupt:
        print("\n[~] Client stopped by user.")
    finally:
        try:
            s.shutdown(1)
        except OSError:
            pass
        s.close()

if __name__ == "__main__":
    main()
