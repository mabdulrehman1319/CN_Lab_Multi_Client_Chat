# server.py - Multi-client chat SERVER (TCP)
# CSC-203L Computer Networks Lab Project - Software House
# X = 10, so the application port is 5000 + 10 = 5010

import socket
import threading
import time

HOST = "0.0.0.0"   # listen on every network card of this device (no change needed)
PORT = 5010        # application port = 5000 + X

clients = {}                      # username -> connected socket
clients_lock = threading.Lock()   # protects the dictionary (many threads use it)


def log(text):
    """Print a line with the time, so the server window shows what happens."""
    print(time.strftime("[%H:%M:%S] ") + text, flush=True)


def get_local_ip():
    """Helper: find this device's IPv4 address on the current network."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # nothing is sent; only picks the card
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "unknown (run ipconfig to see it)"


def send_line(conn, text):
    """Send one protocol message (it ends with a newline). False if it failed."""
    try:
        conn.sendall((text + "\n").encode("utf-8"))
        return True
    except OSError:
        return False


def read_line(conn, buffer):
    """Read from the socket until one full line is available.
    Returns (line, rest_of_buffer), or (None, buffer) if the client has gone."""
    while b"\n" not in buffer:
        data = conn.recv(1024)
        if not data:                 # empty data = the client closed the connection
            return None, buffer
        buffer += data
        if len(buffer) > 8192:       # protect the server from endless junk
            return None, buffer
    line, buffer = buffer.split(b"\n", 1)
    return line.decode("utf-8", errors="replace").strip(), buffer


def broadcast(text, exclude=None):
    """Send a message to every connected user except 'exclude'."""
    with clients_lock:
        targets = [c for name, c in clients.items() if name != exclude]
    for conn in targets:
        send_line(conn, text)


def valid_name(name):
    """Username rule: 1 to 15 letters, digits or underscore."""
    return 1 <= len(name) <= 15 and all(ch.isalnum() or ch == "_" for ch in name)


def name_taken(name):
    with clients_lock:
        return any(n.lower() == name.lower() for n in clients)


def find_user(name):
    """Return (real_name, socket) for a username (not case sensitive)."""
    with clients_lock:
        for n, c in clients.items():
            if n.lower() == name.lower():
                return n, c
    return None, None


def handle_client(conn, addr):
    """Runs in its own thread: one thread for every connected client."""
    username = None
    buffer = b""
    try:
        # Step 1: the first message must be   JOIN <username>
        while username is None:
            line, buffer = read_line(conn, buffer)
            if line is None:
                return
            cmd, _, wanted = line.partition(" ")
            wanted = wanted.strip()
            if cmd.upper() != "JOIN":
                send_line(conn, "ERR First message must be: JOIN <username>")
            elif not valid_name(wanted):
                send_line(conn, "ERR Username must be 1-15 letters, digits or _")
            elif name_taken(wanted):
                send_line(conn, "ERR That username is already in use")
            else:
                with clients_lock:
                    clients[wanted] = conn
                username = wanted

        send_line(conn, "OK")
        log(f"{username} joined from {addr[0]}:{addr[1]}")
        broadcast(f"INFO {username} joined the chat", exclude=username)

        # Step 2: handle the messages of this user until he leaves
        while True:
            line, buffer = read_line(conn, buffer)
            if line is None:
                break
            if not line:
                continue
            cmd, _, rest = line.partition(" ")
            cmd = cmd.upper()

            if cmd == "MSG":                         # message to everyone
                if rest.strip():
                    log(f"{username}: {rest}")
                    broadcast(f"MSG {username} {rest}", exclude=username)
            elif cmd == "PM":                        # private message
                target, _, text = rest.partition(" ")
                real, target_conn = find_user(target)
                if not text.strip():
                    send_line(conn, "ERR Usage: /msg <username> <message>")
                elif target_conn is None:
                    send_line(conn, f"ERR User '{target}' is not online")
                else:
                    send_line(target_conn, f"PM {username} {text}")
                    send_line(conn, f"INFO (private to {real}) {text}")
                    log(f"{username} -> {real} (private)")
            elif cmd == "USERS":                     # list the online users
                with clients_lock:
                    names = ", ".join(sorted(clients))
                send_line(conn, f"USERS {names}")
            elif cmd == "PING":                      # used to measure round-trip time
                send_line(conn, f"PONG {rest}")
            elif cmd == "QUIT":                      # clean leave
                break
            else:
                send_line(conn, "ERR Unknown command")

    except OSError:
        pass          # client crashed or the network dropped: just clean up below
    finally:
        if username:
            with clients_lock:
                clients.pop(username, None)
            log(f"{username} left the chat")
            broadcast(f"INFO {username} left the chat")
        conn.close()


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((HOST, PORT))
    except OSError as err:
        print(f"Cannot start the server on port {PORT}: {err}")
        print("Is another copy of the server already running?")
        return
    server.listen(10)
    server.settimeout(1.0)    # so that Ctrl+C works on Windows too
    log(f"Chat server is running on port {PORT}")
    log(f"Clients must connect to: {get_local_ip()}  (port {PORT})")
    log("Press Ctrl+C to stop the server")
    try:
        while True:
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            log(f"New connection from {addr[0]}:{addr[1]}")
            threading.Thread(target=handle_client, args=(conn, addr),
                             daemon=True).start()
    except KeyboardInterrupt:
        log("Server stopped")
    finally:
        server.close()


if __name__ == "__main__":
    main()
