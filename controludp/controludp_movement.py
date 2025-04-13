import socket
from controludp_crypto import sign_message, verify_message
from controludp_utils import get_input, send_with_ack, flush_udp_socket
import platform

# ------------------------------------------------------------------------------
# Function: movement_client
# ------------------------------------------------------------------------------
# Takes mode, port and client ID as argument. Allows the user to send commands 
# related to movement to the server.
# ------------------------------------------------------------------------------
def movement_client(mode, port, client_id):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    is_windows = platform.system() == "Windows"

    server_addr = (host, port)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(5)
    try:
        while True:
            # Flush the socket in case of any garbage data before next command
            if not is_windows:
                try:
                    flush_udp_socket(sock)
                except Exception as flush_err:
                    print(f"Warning: Error during socket flush: {flush_err}")
                    pass
            command = get_input()
            if command.lower() == 'q':
                break
            if command in ("w", "a", "s", "d"):
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:ACK:{command.upper()}"):
                    print("Movement command acknowledged.")
                else:
                    print("Failed to receive ACK for movement command.")
            elif command == "getpos":
                full_command = f"{client_id}:{command}"
                sock.sendto(sign_message(full_command), server_addr)
                try:
                    data, _ = sock.recvfrom(1024)
                    valid, response = verify_message(data)
                    if valid:
                        parts = response.split(":")
                        if len(parts) == 3 and parts[1] == "POS":
                            coords = parts[2]
                            x_str, y_str = coords.split(",")
                            x = int(x_str)
                            y = int(y_str)
                            print(f"Buggy position: X = {x}, Y = {y}")
                        else:
                            print(f"Unexpected response format: {response}")
                    else:
                        print("Invalid signature on position response.")
                except socket.timeout:
                    print("Timeout waiting for buggy position.")
            else:
                print(f"{command} is not a recognized command.")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()
