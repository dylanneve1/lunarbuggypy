import socket
import random
import time
from buggyudp_crypto import sign_message, verify_message, generate_nonce

INSTRUMENTS = ["Power", "Temperature Sensor", "Pressure Sensor", "Wind Sensor"]

def diagnostics_server(mode, port, auth_client_id, auth_addr):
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

            elif command == "d":
                for x in INSTRUMENTS:
                    status = random.choices(["OK", "WARNING", "FAIL"],weights=[90,9,1], k=1)
                    nonce = generate_nonce()
                    result = f"{x}:{status}:{nonce}"

                    ack = sign_message(f"{client_id}:D_ACK_")
                    sock.sendto(ack, addr)

                    response = sign_message(f"{client_id}:{result}")
                    sock.sendto(response, addr)

                    print(f"Diagnostic run on {x} returned status {status}")
    finally:
        sock.close()
        print("Diagnostics Server Closed")   
