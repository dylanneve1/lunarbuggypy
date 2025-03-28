import socket
from buggyudp_utils import send_with_ack
from buggyudp_crypto import sign_message, verify_message, generate_nonce

def movement(mode, port):
    clients = set()
    client_ip_map = {}

    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))

    print("UDP Movement Server started on port", port)

    try:
        while True:
            data, addr = sock.recvfrom(1024)
            valid, plain_message = verify_message(data)
            if not valid:
                print("Received message with invalid signature, ignoring.")
                continue

            parts = plain_message.split(":", 1)
            if len(parts) < 2:
                print("Invalid message format, ignoring.")
                continue
            client_id, command = parts
            # Handle handshake
            if command == "HANDSHAKE":
                print(f"Received handshake from {client_id} at {addr}")
                nonce = generate_nonce()
                handshake_ack = sign_message(f"{client_id}:HANDSHAKE_ACK:{nonce}")
                sock.sendto(handshake_ack, addr)

                try:
                    data, addr = sock.recvfrom(1024)
                    valid, plain_message = verify_message(data)
                    if not valid:
                        print("Received message with invalid signature, ignoring.")
                        continue

                    parts = plain_message.split(":")
                    if len(parts) < 3:
                        print("Invalid message format in handshake response, ignoring.")
                        continue

                    response_id, response_type, response_nonce = parts
                    if response_id != client_id or response_type != "NONCE_RESPONSE" or response_nonce != nonce:
                        print("Nonce mismatch or client ID mismatch, handshake failed.")
                        continue

                    print(f"Client {client_id} successfully authenticated via nonce challenge.")
                    clients.add(client_id)
                    client_ip_map[client_id] = addr
                    handshake_success = sign_message(f"{client_id}:HANDSHAKE_SUCCESS")
                    sock.sendto(handshake_success, addr)
                    continue  # Exit to wait for next message after handshake

                except socket.timeout:
                    print("Timeout waiting for client handshake response.")
                    continue

            if client_id not in clients:
                print(f"ClientID not authenticated, ignoring message from {addr}.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            expected_addr = client_ip_map.get(client_id)
            if expected_addr != addr:
                print(f"Client ID {client_id} sent message from wrong IP {addr}, expected {expected_addr}. Possible spoofing attempt.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            if command == "GOODBYE":
                sock.sendto(sign_message(f"{client_id}:GOODBYE_ACK"), addr)
                print(f"Client {client_id} said goodbye and disconnected on port {port}")
                clients.remove(client_id)

            print(f"Received from {client_id} at {addr}: {command}")

            response = ""
            match command:
                case 'w':
                    response = "ACK:Moving"
                case 'a':
                    response = "ACK:Moving"
                case 's':
                    response = "ACK:Moving"
                case 'd':
                    response = "ACK:Moving"
                case _:
                    response = "Invalid Command"

            if response:
                signed_response = sign_message(f"{client_id}:{response}")
                sock.sendto(signed_response, addr)
    finally:
        sock.close()
        print("Movement Server closed.")
