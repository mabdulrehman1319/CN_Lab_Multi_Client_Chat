# server.py, Multi-client chat SERVER (TCP)
# Computer Network (CN) Lab Project: Software House
# X = 10, so the application port is 5000 + 10 = 5010

import socket
import threading
import time

HOST = "0.0.0.0"  
PORT = 5010  # port = 5000 + X

clients = {}
clients_lock = threading.Lock()

def log(text):
    """Print a line with the time, so the server window shows what happens."""
    print(time.strftime("[%H:%M:%S] ") + text, flush=True)


def get_local_ip():
    """Helper: find this device's IPv4 address on the current network."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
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
        if not data:  # empty data = the client closed the connection
            return None, buffer
        buffer += data
        if len(buffer) > 8192:  # protect the server from endless junk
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





if __name__ == "__main__":
    main()
