import socket
from main import BUGGY_X_COOD
from main import BUGGY_Y_COOD

# ------------------------------------------------------------------------------
# Function: listen
# ------------------------------------------------------------------------------
# Listens for incoming requests from the Wireguard network from other buggies a-
# nd responds to them with a greeting.
# ------------------------------------------------------------------------------
def listen():
    # WireGuard IP addr
    host = "10.237.0.22"
    print(f"[+] Intercoms RECV host IP is {host}")
    port = 60060
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Open the UDP port for comms
    sock.bind((host, port))
    print(f"[+] Listening for others on port {port}")
    sock.settimeout(1)
    while(1):
        try:
            msg, adr = sock.recvfrom(1024)
            #If we are pinged on that port, respond with our IP.
            response = "Hello from: " + host
            response = response.encode()
            sock.sendto(response, adr)
            print(f"[+] Sent Greeting to {adr[0]}")
        except TimeoutError:
            continue

def listen_coords():
    host = "10.237.0.22"
    print(f"[+] Coords RECV host IP is {host}")
    port = 50050
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    print(f"[+] Listening on port {port} for coords requests")
    sock.settimeout(1)
    while(1):
        try:
            msg, adr = sock.recvfrom(1024)
            response = f"({BUGGY_X_COOD}, {BUGGY_Y_COOD})".encode()
            sock.sendto(response, adr)
            print(f"[+] Sent Coords to {adr[0]}")
        except TimeoutError:
            continue
            

if __name__ == "__main__":
    listen()
