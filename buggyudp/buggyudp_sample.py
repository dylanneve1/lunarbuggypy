import socket
import random
from buggyudp_crypto import sign_message, verify_message, generate_nonce 
from datetime import datetime

sample_log = {
    "soil": [],
    "air": []
}

def sample_air(x, y):
    sample = random.randint(0,255)
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    sample_log["air"].append({
        "value": sample,
        "timestamp": timestamp,
        "x": x,
        "y": y
    })
    print(f"[+] Took air sample of {sample} at ({x}, {y}) on {timestamp}.")
    

def sample_soil(x, y):
    sample = random.randint(0,255)
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    sample_log["soil"].append({
        "value": sample,
        "timestamp": timestamp,
        "x": x,
        "y": y
    })
    print(f"[+] Took soil sample of {sample} at ({x}, {y}) on {timestamp}.")
    

# ------------------------------------------------------------------------------
# Function: sample_server
# ------------------------------------------------------------------------------
# Takes in a host address (mode), port and authenticated address and client. Li-
# stens for messages, only accepting from the authenticated client and address.
# Waits for soil or air sampling commands or GOODBYE command.
# ------------------------------------------------------------------------------
def sample_server(mode, port, auth_client_id, auth_addr, BUGGY_X_COOD, BUGGY_Y_COOD):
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

            if command == "sample_log":
                print(f"[+] Sending all samples to {client_id}")

                sock.sendto(sign_message(f"{client_id}:SAMPLE LOG_ACK"),addr)

                response_lines = []

                for sample_type in ("soil", "air"):
                    formatted = "$".join(
                        f"{entry['value']}@{entry['timestamp']}@{entry['x']},{entry['y']}" for entry in sample_log[sample_type]
                    )
                    response_lines.append(f"{sample_type}={formatted}")

                response_message = f"{client_id}:SAMPLES:" + ";".join(response_lines)
                sock.sendto(sign_message(response_message), addr)
                continue

            response = ""
            match command.lower():
                case 'soil':
                    sock.sendto(sign_message(f"{client_id}:SOIL_ACK"), addr)
                    sample_soil(BUGGY_X_COOD.value, BUGGY_Y_COOD.value)
                case 'air':
                    sock.sendto(sign_message(f"{client_id}:AIR_ACK"), addr)
                    sample_air(BUGGY_X_COOD.value, BUGGY_Y_COOD.value)

    finally:
        sock.close()
        print("Lunar Sampling Server closed.")
