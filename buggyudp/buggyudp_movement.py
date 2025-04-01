import socket
from buggyudp_utils import send_with_ack
from buggyudp_crypto import sign_message, verify_message, generate_nonce

# ------------------------------------------------------------------------------
# Function: movement
# ------------------------------------------------------------------------------
# Takes in a host address (mode), port and authenticated address and client. Li-
# stens for messages, only accepting from the authenticated client and address.
# Waits for movement commands or GOODBYE command.
# ------------------------------------------------------------------------------
def movement(mode, port, auth_client_id, auth_addr):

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

            if client_id != auth_client_id:
                print(f"ClientID not authenticated, ignoring message from {addr}.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            if command == "GOODBYE":
                sock.sendto(sign_message(f"{client_id}:GOODBYE_ACK"), addr)
                print(f"Client {client_id} said goodbye and disconnected on port {port}")
                break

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
