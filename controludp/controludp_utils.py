import socket
from controludp_crypto import verify_message, sign_message

# ------------------------------------------------------------------------------
# Function: send_with_ack
# ------------------------------------------------------------------------------
# Takes in a socket, host address, port and expected acknowledgement, uses defa-
# ult timeout of 3s and max retries of 3.
# ------------------------------------------------------------------------------
def send_with_ack(sock, packet, addr, expected_ack, max_retries=3, timeout=3):
    original_timeout = sock.gettimeout()
    sock.settimeout(timeout)
    for attempt in range(max_retries):
        try:
            sock.sendto(packet, addr)
            ack, _ = sock.recvfrom(1024)
            valid, plain_ack = verify_message(ack)
            if valid and plain_ack == expected_ack:
                print(f"Received expected ACK: {plain_ack}")
                sock.settimeout(original_timeout)
                return True
            else:
                print(f"Received unexpected ACK: {plain_ack if valid else ack} (Expected: {expected_ack}), attempt {attempt+1}/{max_retries}")
        except socket.timeout:
            print(f"Timeout waiting for {expected_ack}, attempt {attempt+1}/{max_retries}")
        except Exception as e:
            print(f"Error in send_with_ack: {e}")
    sock.settimeout(original_timeout)
    return False

# ------------------------------------------------------------------------------
# Function: flush_udp_socket
# ------------------------------------------------------------------------------
# Takes in a socket, enables non-blocking mode and flushes any lingering data.
# ------------------------------------------------------------------------------
def flush_udp_socket(sock):
    sock.setblocking(False)  # Set socket to non-blocking mode
    try:
        while True:
            data, addr = sock.recvfrom(4096)
            # Optionally print/log what was flushed
            # print(f"Flushed message from {addr}: {data}")
    except BlockingIOError:
        pass  # No more data to read
    finally:
        sock.setblocking(True)  # Restore blocking mode if needed

# ------------------------------------------------------------------------------
# Function: get_input
# ------------------------------------------------------------------------------
# Gets an input command using input()
# ------------------------------------------------------------------------------
def get_input():
    command = input("Please Input Command: ")
    while not command:
        command = input("Please Input Command: ")
    return command

# ------------------------------------------------------------------------------
# Function: send_goodbye_to_all
# ------------------------------------------------------------------------------
# Says goodbye to all ports opened for client when existing, to make sure server
# closes them as transaction is now over. Make sure we receieve ACK.
# ------------------------------------------------------------------------------
def send_goodbye_to_all(mode, client_id, port_map):
    if mode == "server":
        host = "46.7.192.25"
    elif mode:
        host = mode
    else:
        host = socket.gethostname()

    for service_name, port in port_map.items():
        try:
            addr = (host, port)
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(3)

            goodbye_msg = sign_message(f"{client_id}:GOODBYE")
            expected_ack = f"{client_id}:GOODBYE_ACK"

            print(f"[-] Sending GOODBYE to {service_name} on port {port}...")

            success = send_with_ack(sock, goodbye_msg, addr, expected_ack)

            if success:
                print(f"[✓] {service_name} on port {port} acknowledged shutdown.")
            else:
                print(f"[!] {service_name} on port {port} failed to acknowledge after retries.")

            sock.close()
        except Exception as e:
            print(f"[!] Error shutting down {service_name} on port {port}: {e}")

# ------------------------------------------------------------------------------
# Function: request_stream_control
# ------------------------------------------------------------------------------
# Requests to launch a video stream on buggy.
# ------------------------------------------------------------------------------
def request_stream_control(sock, server_addr, client_id, command):
    print(f"[+] Requesting {command}...")
    full_command = sign_message(f"{client_id}:{command}")
    expected_ack = f"{client_id}:ACK:{command}"
    if send_with_ack(sock, full_command, server_addr, expected_ack, max_retries=5, timeout=5):
        print(f"[+] {command} acknowledged by server.")
        return True
    else:
        print(f"[!] Failed to get acknowledgment for {command}.")
        return False