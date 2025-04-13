import socket
import random
from buggyudp_crypto import sign_message, verify_message, generate_nonce 
from datetime import datetime

# Updated sample_log to store "soil" and "radiation" samples.
sample_log = {
    "soil": [],
    "radiation": []
}

def sample_radiation(x, y):
    # Simulating a radiation sensor reading in microSieverts per hour (µSv/h)
    sample = round(random.uniform(0.1, 10.0), 2)
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    sample_log["radiation"].append({
        "value": sample,
        "timestamp": timestamp,
        "x": x,
        "y": y
    })
    print(f"[+] Took radiation sample of {sample} µSv/h at ({x}, {y}) on {timestamp}.")

def sample_soil(x, y):
    # Simulating a soil (regolith) density measurement in g/cm^3
    sample = round(random.uniform(1.0, 2.0), 2)
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    sample_log["soil"].append({
        "value": sample,
        "timestamp": timestamp,
        "x": x,
        "y": y
    })
    print(f"[+] Took soil sample of {sample} g/cm³ at ({x}, {y}) on {timestamp}.")

# ------------------------------------------------------------------------------
# Function: sample_server
# ------------------------------------------------------------------------------
# Takes in a host address (mode), port and authenticated address and client.
# Listens for messages, only accepting from the authenticated client and address.
# Waits for soil or radiation sampling commands or GOODBYE command.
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
                sock.sendto(sign_message(f"{client_id}:SAMPLE_LOG_ACK"), addr)

                response_lines = []

                for sample_type in ("soil", "radiation"):
                    formatted = "$".join(
                        f"{entry['value']}@{entry['timestamp']}@{entry['x']},{entry['y']}" for entry in sample_log[sample_type]
                    )
                    response_lines.append(f"{sample_type}={formatted}")

                response_message = f"{client_id}:SAMPLES:" + ";".join(response_lines)
                sock.sendto(sign_message(response_message), addr)
                continue

            match command.lower():
                case 'soil':
                    sock.sendto(sign_message(f"{client_id}:SOIL_ACK"), addr)
                    sample_soil(BUGGY_X_COOD.value, BUGGY_Y_COOD.value)
                case 'radiation':
                    sock.sendto(sign_message(f"{client_id}:RADIATION_ACK"), addr)
                    sample_radiation(BUGGY_X_COOD.value, BUGGY_Y_COOD.value)

    finally:
        sock.close()
        print("Lunar Sampling Server closed.")
