import socket
from controludp_crypto import sign_message, verify_message
from controludp_utils import flush_udp_socket
import platform

def diagnostics_client(mode, port, client_id):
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
            command = input("Enter diagnostics command ('d' for diagnostics, or 'q' to quit): ")
            if command.lower() == 'q':
                break
            elif command.lower() == 'd':
                full_command = f"{client_id}:d"
                retries = 3
                success = False
                while retries > 0:
                    sock.sendto(sign_message(full_command), server_addr)
                    try:
                        data, _ = sock.recvfrom(4096)
                        valid, response = verify_message(data)
                        if valid and response.startswith(f"{client_id}:D_ACK:"):
                            # Extract sample data after the prefix and split by '|'
                            sample_data = response[len(f"{client_id}:D_ACK:"):]
                            samples = sample_data.split("|")
                            print("Diagnostic data:")
                            for sample in samples:
                                print(sample)
                            success = True
                            break
                        else:
                            print("Received unexpected response, retrying...")
                    except socket.timeout:
                        print("Timeout waiting for diagnostics ACK, retrying...")
                    retries -= 1
                if not success:
                    print("Failed to receive valid diagnostics ACK after retries.")
            else:
                print(f"{command} is not a recognized command.")
    finally:
        sock.close()
        print("Diagnostics Client closed")
