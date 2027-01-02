# client.py Multi-client chat (TCP)
# Computer Network (CN) Lab Project: Software House
# X = 10, so the application port is 5000 + 10 = 5010

import socket
import sys
import threading
import time

SERVER_IP = "192.168.1.10" #change this to ip address of server device
SERVER_PORT = 5010  # application port = 5000 + X 

if len(sys.argv) > 1:  # optional:  python client.py 192.168.43.1
    SERVER_IP = sys.argv[1]

running = True   # becomes False when the chat ends


def send_line(sock, text):
    """Send one protocol message (it ends with a newline). False if it failed."""
    try:
        sock.sendall((text + "\n").encode("utf-8"))
        return True
    except OSError:
        return False


def read_line(sock, buffer):
    """Read from the socket until one full line is available.
    Returns (line, rest_of_buffer), or (None, buffer) if the server has gone."""
    while b"\n" not in buffer:
        data = sock.recv(1024)
        if not data:
            return None, buffer
        buffer += data
    line, buffer = buffer.split(b"\n", 1)
    return line.decode("utf-8", errors="replace").strip(), buffer


def connect_to_server():
    """Open the TCP connection. Shows a clear message if the server is unreachable."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)    # do not wait forever
    try:
        sock.connect((SERVER_IP, SERVER_PORT))
    except socket.timeout:
        print(f"Cannot reach the server at {SERVER_IP}:{SERVER_PORT} (timed out).")
        print("Check: same Wi-Fi/hotspot as the server, correct IP, firewall.")
    except ConnectionRefusedError:
        print(f"The server at {SERVER_IP} refused the connection.")
        print("Check: is server.py running, and is it using port 5010?")
    except socket.gaierror:
        print(f"'{SERVER_IP}' is not a valid address. Fix SERVER_IP in client.py.")
    except OSError as err:
        print(f"Cannot connect to the server: {err}")
    else:
        sock.settimeout(None)
        return sock
    sock.close()
    return None


def show(line, ping_start):
    """Print one message that came from the server."""
    kind, _, rest = line.partition(" ")
    if kind == "MSG":
        sender, _, text = rest.partition(" ")
        print(f"\r[{sender}] {text}")
    elif kind == "PM":
        sender, _, text = rest.partition(" ")
        print(f"\r[PRIVATE from {sender}] {text}")
    elif kind == "INFO":
        print(f"\r*** {rest}")
    elif kind == "USERS":
        print(f"\rOnline users: {rest}")
    elif kind == "PONG":
        try:
            ms = (time.perf_counter() - float(rest)) * 1000
            print(f"\rRound-trip time to the server: {ms:.2f} ms")
        except ValueError:
            pass
    elif kind == "ERR":
        print(f"\r[!] {rest}")
    print("> ", end="", flush=True)
def receive_loop(sock, buffer):
    """Runs in its own thread: prints everything the server sends."""
    global running
    while running:
        try:
            line, buffer = read_line(sock, buffer)
        except OSError:
            line = None
        if line is None:
            if running:
                print("\n[!] Connection to the server was lost. Press Enter to exit.")
            running = False
            return
        show(line, None)


HELP = """Commands:
  <text>                 send a message to everyone
  /msg <user> <text>     send a private message
  /users                 list the online users
  /rtt                   measure the round-trip time to the server
  /help                  show this help
  /quit                  leave the chat"""


def main():
    global running
    sock = connect_to_server()
    if sock is None:
        return

    # Choose a username; the server answers OK or ERR (for example: name in use)
    buffer = b""
    try:
        while True:
            name = input("Choose a username (letters, digits, _): ").strip()
            if not name:
                continue
            send_line(sock, f"JOIN {name}")
            reply, buffer = read_line(sock, buffer)
            if reply is None:
                print("The server closed the connection.")
                return
            if reply == "OK":
                break
            print(reply.replace("ERR ", "[!] ", 1))
    except (OSError, KeyboardInterrupt, EOFError):
        print("\nCould not join the chat.")
        sock.close()
        return

    print(f"Connected to {SERVER_IP}:{SERVER_PORT} as {name}.")
    print(HELP)
    threading.Thread(target=receive_loop, args=(sock, buffer), daemon=True).start()

    while running:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            text = "/quit"
        if not running:
            break
        if not text:
            continue   # ignore empty input
        if text.startswith("/"):
            cmd, _, rest = text.partition(" ")
            cmd = cmd.lower()
            if cmd == "/quit":
                send_line(sock, "QUIT")
                break
            elif cmd == "/users":
                ok = send_line(sock, "USERS")
            elif cmd == "/msg":
                target, _, msg = rest.strip().partition(" ")
                if not target or not msg.strip():
                    print("Usage: /msg <username> <message>")
                    continue
                ok = send_line(sock, f"PM {target} {msg.strip()}")
            elif cmd == "/rtt":
                ok = send_line(sock, f"PING {time.perf_counter()}")
            elif cmd == "/help":
                print(HELP)
                continue
            else:
                print("Unknown command. Type /help to see the commands.")
                continue
        else:
            ok = send_line(sock, f"MSG {text}")
        if not ok:
            print("[!] Could not send: the connection to the server is lost.")
            break

    running = False
    sock.close()
    print("You left the chat.")


if __name__ == "__main__":
    main()
