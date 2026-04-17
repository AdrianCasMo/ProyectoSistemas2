import socket
import threading
import hashlib
import time
import os

HOST = "0.0.0.0"
PORT = 8888
CACHE_TTL = 60

CACHE_DIR = "cache"

# Crear carpeta cache si no existe
if not os.path.exists(CACHE_DIR):
    os.makedirs(CACHE_DIR)

cache = {}
cache_lock = threading.Lock()

stats = {"hits": 0, "misses": 0}
stats_lock = threading.Lock()


# =========================
# CACHE
# =========================
def get_cache_key(key):
    return hashlib.md5(key.encode()).hexdigest()


def get_from_cache(key):
    # RAM
    with cache_lock:
        if key in cache:
            data, ts = cache[key]
            if time.time() - ts < CACHE_TTL:
                return data
            del cache[key]

    # DISCO
    filepath = os.path.join(CACHE_DIR, key)
    if os.path.exists(filepath):
        try:
            with open(filepath, "rb") as f:
                data = f.read()

            # volver a RAM
            with cache_lock:
                cache[key] = (data, time.time())

            print(">>> CACHE DESDE DISCO <<<")
            return data
        except Exception as e:
            print(f"[ERROR LEYENDO CACHE DISCO] {e}")

    return None


def save_to_cache(key, data):
    # RAM
    with cache_lock:
        cache[key] = (data, time.time())

    # DISCO
    filepath = os.path.join(CACHE_DIR, key)
    try:
        with open(filepath, "wb") as f:
            f.write(data)
    except Exception as e:
        print(f"[ERROR GUARDANDO CACHE DISCO] {e}")


def clear_cache():
    with cache_lock:
        cache.clear()

    for file in os.listdir(CACHE_DIR):
        try:
            os.remove(os.path.join(CACHE_DIR, file))
        except:
            pass

    print(">>> CACHE LIMPIADO (RAM + DISCO) <<<")


# =========================
# UTILIDADES
# =========================
def recv_request(sock):
    data = b""
    sock.settimeout(1)

    while b"\r\n\r\n" not in data:
        try:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
        except socket.timeout:
            break

    return data


def recv_all(sock):
    data = b""
    sock.settimeout(1)

    while True:
        try:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
        except socket.timeout:
            break

    return data


# =========================
# CLIENT HANDLER
# =========================
def handle_client(conn):
    try:
        request = recv_request(conn)
        if not request:
            return

        text = request.decode(errors="ignore")
        lines = text.split("\r\n")
        first_line = lines[0]

        print(f"[REQUEST] {first_line}")

        parts = first_line.split(" ")
        if len(parts) < 3:
            return

        method, url, version = parts

        # =========================
        # LIMPIAR CACHE (endpoint)
        # =========================
        if "clear-cache" in first_line:
            clear_cache()
            conn.sendall(b"HTTP/1.1 200 OK\r\n\r\nCache cleared")
            return

        # =========================
        # HTTPS (CONNECT)
        # =========================
        if method == "CONNECT":
            host, port = url.split(":")
            port = int(port)

            print(f"[HTTPS] {host}:{port}")

            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.connect((host, port))

            conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")

            def forward(source, destination):
                try:
                    while True:
                        data = source.recv(4096)
                        if not data:
                            break
                        destination.sendall(data)
                except:
                    pass

            t1 = threading.Thread(target=forward, args=(conn, srv))
            t2 = threading.Thread(target=forward, args=(srv, conn))

            t1.start()
            t2.start()

            t1.join()
            t2.join()

            srv.close()
            return  # 🔴 IMPORTANTE

        # =========================
        # HTTP NORMAL
        # =========================
        host = None
        port = 80
        new_headers = []

        for line in lines[1:]:
            if line.lower().startswith("host:"):
                hp = line.split(":", 1)[1].strip()
                if ":" in hp:
                    host, port = hp.rsplit(":", 1)
                    port = int(port)
                else:
                    host = hp

            if line.lower().startswith(("proxy-connection", "connection")):
                continue

            new_headers.append(line)

        if not host:
            return

        # URL → path
        if url.startswith("http://"):
            path = url[7:]
            path = "/" + "/".join(path.split("/")[1:]) if "/" in path else "/"
        else:
            path = url

        new_headers.append("Connection: close")

        clean_request = f"{method} {path} HTTP/1.0\r\n"
        clean_request += "\r\n".join(new_headers)
        clean_request += "\r\n\r\n"

        # =========================
        # CACHE
        # =========================
        cache_key = get_cache_key(f"{host}:{path}")
        cached = get_from_cache(cache_key)

        if cached:
            with stats_lock:
                stats["hits"] += 1
                total = stats["hits"] + stats["misses"]
                rate = stats["hits"] / total * 100

            print(f"[CACHE HIT] {host}{path} ({rate:.1f}%)")
            conn.sendall(cached)
            print(">>> USANDO CACHE <<<")
            return

        with stats_lock:
            stats["misses"] += 1

        # =========================
        # REQUEST AL SERVIDOR
        # =========================
        start = time.time()

        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.settimeout(10)
        srv.connect((host, port))
        srv.sendall(clean_request.encode())

        response = recv_all(srv)
        srv.close()

        elapsed = (time.time() - start) * 1000

        total = stats["hits"] + stats["misses"]
        rate = stats["hits"] / total * 100

        print(f"[CACHE MISS] {host}{path} {elapsed:.1f}ms ({rate:.1f}%)")

        # 🔴 SOLO cachear GET
        if method != "GET":
            conn.sendall(response)
            return

        if response:
            save_to_cache(cache_key, response)
            conn.sendall(response)

    except Exception as e:
        print(f"[ERROR] {e}")
    finally:
        conn.close()


# =========================
# SERVER
# =========================
def start_proxy():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    srv.bind((HOST, PORT))
    srv.listen(50)

    print(f"[PROXY] Running on {HOST}:{PORT}")

    while True:
        conn, addr = srv.accept()
        print(f"[CONNECTION] {addr}")

        t = threading.Thread(target=handle_client, args=(conn,))
        t.daemon = True
        t.start()


if __name__ == "__main__":
    start_proxy()