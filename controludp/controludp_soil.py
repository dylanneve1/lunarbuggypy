import socket
from controludp_crypto import generate_secure_client_id, sign_message, verify_message, handshake_handler
from controludp_utils import send_with_ack

def soil_client(mode, port):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    server_addr = (host, port)

    client_id = generate_secure_client_id()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(5)

    while handshake_handler(client_id, sock, server_addr) == False:
        print(f"Handshake failed. {server_addr} is not responding.")

    try:
        while True:
            command = input("Enter soil command ('soil' for soil sample, 'air' for air sample, or 'q' to quit): ")
            if command.lower() == 'q':
                full_command = f"{client_id}:GOODBYE"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:GOODBYE_ACK"):
                    print("Goodbye acknowledged.")
                break
            if command in ("soil", "air"):
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:{command.upper()}_ACK"):
                    print("Command acknowledged.")
                else:
                    print("Failed to receive ACK for command.")
            else:
                print(f"{command} is not a recognized command")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()
