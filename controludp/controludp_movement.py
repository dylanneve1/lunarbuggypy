import socket
from controludp_crypto import generate_secure_client_id, sign_message, verify_message
from controludp_utils import get_input, send_with_ack

# ------------------------------------------------------------------------------
# Function: movement
# ------------------------------------------------------------------------------
# Takes mode, port and client ID as argument. Allows the user to send commands 
# related to movement to the server.
# ------------------------------------------------------------------------------
def movement(mode, port, client_id):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()
    server_addr = (host, port)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(5)

    # Set a shorter timeout for subsequent commands
    sock.settimeout(1)
    try:
        while True:
            command = get_input()
            if command.lower() == 'q':
                break
            if command in ("w", "a", "s", "d"):
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:ACK:Moving"):
                    print("Movement command acknowledged.")
                else:
                    print("Failed to receive ACK for movement command.")
            else:
                print(f"{command} is not a recognized command.")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()
