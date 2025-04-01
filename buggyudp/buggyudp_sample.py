import socket
import random
from buggyudp_crypto import sign_message, verify_message, generate_nonce

air_samples = set()
soil_samples = set()

def sample_air():
    sample = random.randint(0,255)
    print(f"[+] Took air sample of {sample}.")
    air_samples.add(sample)

def sample_soil():
    sample = random.randint(0,255)
    print(f"[+] Took soil sample of {sample}.")
    soil_samples.add(sample)

# ------------------------------------------------------------------------------
# Function: sample_server
# ------------------------------------------------------------------------------
# Takes in a host address (mode), port and authenticated address and client. Li-
# stens for messages, only accepting from the authenticated client and address.
# Waits for soil or air sampling commands or GOODBYE command.
# ------------------------------------------------------------------------------
def sample_server(mode, port, auth_client_id, auth_addr):
    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))

    try:
        while True:
            try:
                data, addr = sock.recvfrom(1024)
            except Exception as e:
                print(f"Error receiving command: {e}")
                continue

            if addr[0] != auth_addr[0]:
                print(f"Received message from wrong IP {addr}, expected {auth_addr}. Possible spoofing attempt.")
                continue

            valid, plain_message = verify_message(data)
            if not valid:
                print("Received message with invalid signature, ignoring.")
                continue

            parts = plain_message.split(":", 1)
            if len(parts) < 2:
                print("Invalid message format, ignoring.")
                continue

            client_id, command = parts
            print(f"Received from {client_id} at {addr}: {command}")

            if client_id != auth_client_id:
                print(f"ClientID not authenticated, ignoring message from {addr}.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            if command == "GOODBYE":
                sock.sendto(sign_message(f"{client_id}:GOODBYE_ACK"), addr)
                print(f"Client {client_id} said goodbye and disconnected on port {port}")
                break

            response = ""
            match command.lower():
                case 'soil':
                    sock.sendto(sign_message(f"{client_id}:SOIL_ACK"), addr)
                    sample_soil()
                case 'air':
                    sock.sendto(sign_message(f"{client_id}:AIR_ACK"), addr)
                    sample_air()

    finally:
        sock.close()
        print("Lunar Sampling Server closed.")
