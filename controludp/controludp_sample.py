import socket
from controludp_crypto import generate_secure_client_id, sign_message, verify_message
from controludp_utils import send_with_ack

# ------------------------------------------------------------------------------
# Function: sample_client
# ------------------------------------------------------------------------------
# Takes mode, port and client ID as argument. Allows the user to send commands 
# related to the soil and air sampling.
# ------------------------------------------------------------------------------
def sample_client(mode, port, client_id):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    server_addr = (host, port)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(5)

    try:
        while True:
            command = input("Enter sample command ('soil' for soil sample, 'air' for air sample, or 'q' to quit): ")
            if command.lower() == 'q':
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
