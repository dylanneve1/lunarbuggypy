import socket
from controludp_utils import get_input, flush_udp_socket
import platform

# ------------------------------------------------------------------------------
# Function: intercom
# ------------------------------------------------------------------------------
# Communicates with buggy's intercoms, sends a command to launch a scan on the
# Wireguard network for other buggies.
# ------------------------------------------------------------------------------
def intercom(mode):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    is_windows = platform.system() == "Windows"

    port = 45000

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_addr = (host, port)
    sock.settimeout(30)

    try:
        while True:
            # Flush the socket in case of any garbage data before next command
            if not is_windows:
                try:
                    flush_udp_socket(sock)
                except Exception as flush_err:
                    print(f"Warning: Error during socket flush: {flush_err}")
                    pass
            try:
                command = get_input()
                if command.lower() == 'q':
                    break
                elif command.lower() == "scan":
                    sock.sendto(command.encode(), server_addr)
                elif command.lower() == "find_coords":
                    sock.sendto(command.encode(), server_addr)
                else:
                    print(f"Invalid command {command}.")
                    continue
                
                data, addr = sock.recvfrom(1024)
                print("Response:", data.decode())

            except socket.timeout:
                print("Request Timed Out")
                continue
    finally:
        sock.close()
