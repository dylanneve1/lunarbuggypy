import socket
from controludp_crypto import generate_secure_client_id, sign_message, verify_message, handshake_handler
from controludp_utils import send_with_ack

def settings_client(mode, port):
    # Determine server host: if mode=="server", use production server IP; otherwise, use provided mode or local hostname.
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()
    server_addr = (host, port)

    # Generate a new dynamic secure client ID.
    client_id = generate_secure_client_id()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(5)

    while handshake_handler(client_id, sock, server_addr) == False:
        print(f"Handshake failed. {server_addr} is not responding.")

    # Main loop: send simulation commands.
    try:
        while True:
            command = input("Enter command ('simulation_on' or 'simulation_off', or 'q' to quit): ")
            if command.lower() == 'q':
                full_command = f"{client_id}:GOODBYE"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:GOODBYE_ACK"):
                    print("Goodbye acknowledged.")
                break
            if command in ("simulation_off", "simulation_on"):
                full_command = f"{client_id}:{command}"
                # Expect an ACK with the format "{client_id}:ACK:SIM_ON" or "{client_id}:ACK:SIM_OFF"
                expected_ack = f"{client_id}:ACK:{'SIM_ON' if command == 'simulation_on' else 'SIM_OFF'}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack):
                    print(f"Received acknowledgment: {expected_ack}")
                else:
                    print("No valid acknowledgment received.")
            else:
                print(f"{command} is not a recognized command.")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()
