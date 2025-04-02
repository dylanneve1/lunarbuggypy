import socket
import multiprocessing
import random
import sys
from collections import defaultdict

from buggyudp_crypto import sign_message, verify_message, generate_nonce
from buggyudp_sample import sample_server
from buggyudp_image import image_server
from buggyudp_video import video_server
from buggyudp_movement import movement_server
from buggyudp_settings import settings_server
from buggyudp_intercoms_recv import listen
from buggyudp_intercoms_recv import listen_coords
from buggyudp_intercoms_search import intercom
from buggyudp_intercoms_search import find_coords
from buggyudp_diagnostics import diagnostics_server

from multiprocessing import Process, Value
# Shared memory for buggy coordinates
BUGGY_X_COOD = Value('i', 0)
BUGGY_Y_COOD = Value('i', 0)

STREAM_MODE = Value('i', 0)

# Blacklist logic
BLACKLIST = {}
FAILED_HANDSHAKES = defaultdict(int)
MAX_FAILED_ATTEMPTS = 10

# Port used for initial authentication
AUTH_PORT = 6000

# Range of forwarded ports
PORT_RANGE = (40000, 50000)

# Used ports and service mappings
USED_PORTS = set()
open_services = {
    "sample": set(),
    "image": set(),
    "movement": set(),
    "settings": set(),
    "video": set(),
    "diagnostics": set()
}

SERVICE_MAP = {
    "sample": sample_server,
    "image": image_server,
    "movement": movement_server,
    "settings": settings_server,
    "video": video_server,
    "diagnostics": diagnostics_server
}

# ------------------------------------------------------------------------------
# Function: get_available_port
# ------------------------------------------------------------------------------
# Generates an available port
# ------------------------------------------------------------------------------
def get_available_port():
    while True:
        port = random.randint(*PORT_RANGE)
        if port not in USED_PORTS:
            USED_PORTS.add(port)
            return port

# ------------------------------------------------------------------------------
# Function: launch_service
# ------------------------------------------------------------------------------
# Takes in service name, mode, port, client_id and addr as arguments and launch-
# es a service on that port using multiprocessing.
# ------------------------------------------------------------------------------
def launch_service(service_name, mode, port, client_id, addr):
    service_fn = SERVICE_MAP[service_name]
    if (service_name == "movement" or service_name == "sample"): # Movement takes additional arguments
        p = multiprocessing.Process(
            target=service_fn,
            args=(mode, port, client_id, addr, BUGGY_X_COOD, BUGGY_Y_COOD),
            daemon=True
        )
    elif (service_name == "settings" or service_name == "video"): # Video takes additional arguments
        p = multiprocessing.Process(
            target=service_fn,
            args=(mode, port, client_id, addr, STREAM_MODE),
            daemon=True
        )
    else:
        p = multiprocessing.Process(
            target=service_fn,
            args=(mode, port, client_id, addr),
            daemon=True
        )
    p.start()
    open_services[service_name].add(port)
    print(f"[+] Launched {service_name} service on port {port} for {client_id} at {addr}")
    return port

# ------------------------------------------------------------------------------
# Function: fail_handshake
# ------------------------------------------------------------------------------
# Fails a handshake for a specific IP, if breached max fails add to blacklist.
# ------------------------------------------------------------------------------
def fail_handshake(ip):
    FAILED_HANDSHAKES[ip] += 1
    if FAILED_HANDSHAKES[ip] >= MAX_FAILED_ATTEMPTS and ip not in BLACKLIST:
        BLACKLIST[ip] = True
        print(f"[!] Blacklisted IP {ip} after {MAX_FAILED_ATTEMPTS} failed handshakes.")

# ------------------------------------------------------------------------------
# Function: auth_server
# ------------------------------------------------------------------------------
# The main authentication server used for launching services, open on AUTH_PORT.
# Authenticates users and opens ephemeral ports bound to their client_id and ad-
# dress. A random nonce is generated and used for authentication.
# ------------------------------------------------------------------------------
def auth_server(mode):
    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, AUTH_PORT))
    print(f"[+] Auth server started on port {AUTH_PORT}")

    while True:
        try:
            data, addr = sock.recvfrom(1024)
            ip = addr[0]
            if ip in BLACKLIST:
                continue
            valid, plain_msg = verify_message(data)
            if not valid:
                print("[-] Invalid message signature.")
                continue

            parts = plain_msg.split(":")
            if len(parts) < 2:
                print("[-] Malformed handshake.")
                fail_handshake(ip)
                continue

            client_id, command = parts[0], parts[1]
            if command != "HANDSHAKE":
                print(f"[-] Invalid command from {addr}")
                fail_handshake(ip)
                continue

            # Challenge nonce
            nonce = generate_nonce()
            sock.sendto(sign_message(f"{client_id}:HANDSHAKE_ACK:{nonce}"), addr)

            # Receive response
            data, _ = sock.recvfrom(1024)
            valid, response = verify_message(data)
            if not valid:
                print("[-] Invalid handshake response.")
                fail_handshake(ip)
                continue

            parts = response.split(":")
            if len(parts) != 3:
                fail_handshake(ip)
                continue
            r_id, r_type, r_nonce = parts
            if r_id != client_id or r_type != "NONCE_RESPONSE" or r_nonce != nonce:
                print("[-] Nonce mismatch or bad ID.")
                fail_handshake(ip)
                continue

            print(f"[+] Authenticated client {client_id} at {addr}")
            FAILED_HANDSHAKES[ip] = 0

            # Launch services for this client
            port_mapping = {}
            for name in SERVICE_MAP:
                port = get_available_port()
                port_mapping[name] = port
                launch_service(name, mode, port, client_id, addr)

            # Send port list to client
            response_msg = f"{client_id}:SERVICE_PORTS:" + ":".join(f"{k.upper()}={v}" for k, v in port_mapping.items())
            sock.sendto(sign_message(response_msg), addr)

        except Exception as e:
            print(f"[!] Auth error: {e}")

if __name__ == "__main__":
    multiprocessing.freeze_support()
    mode = None
    intercoms = None
    if len(sys.argv) > 2:
        intercoms = sys.argv[1]
        mode = sys.argv[2]
    elif len(sys.argv) > 1:
        if (sys.argv[1] == "coms"):
            intercoms = sys.argv[1]
        else:
            mode = sys.argv[1]
    if (intercoms == "coms"):
        # Start intercoms services
        listen = multiprocessing.Process(
            target=listen,
            daemon=True
        )
        listen.start()
        intercom = multiprocessing.Process(
            target=intercom,
            daemon=True
        )
        intercom.start()
        listen_coords = multiprocessing.Process(
            target=listen_coords,
            args=(BUGGY_X_COOD, BUGGY_Y_COOD),
            daemon=True
        )
        listen_coords.start()
    # Launch the auth server
    auth_server(mode)
