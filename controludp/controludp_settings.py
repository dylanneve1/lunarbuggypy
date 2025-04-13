import socket
from controludp_crypto import sign_message
from controludp_utils import send_with_ack, flush_udp_socket
import platform

# ------------------------------------------------------------------------------
# Function: settings_client
# ------------------------------------------------------------------------------
# Takes mode, port and client ID as argument. Allows the user to send commands 
# related to the moon simulation.
# ------------------------------------------------------------------------------
def settings_client(mode, port, client_id):
    # Determine server host: if mode=="server", use production server IP; otherwise, use provided mode or local hostname.
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()
    server_addr = (host, port)

    is_windows = platform.system() == "Windows"

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(5)

    # Main loop: send simulation commands.
    try:
        while True:
            # Flush the socket in case of any garbage data before next command
            if not is_windows:
                try:
                    flush_udp_socket(sock)
                except Exception as flush_err:
                    print(f"Warning: Error during socket flush: {flush_err}")
                    pass
            command = input("Enter command ('simulation_on' or 'simulation_off', or 'q' to quit): ")
            if command.lower() == 'q':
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
