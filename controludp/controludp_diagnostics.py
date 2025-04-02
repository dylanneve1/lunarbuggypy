import socket
from controludp_crypto import sign_message, verify_message
from controludp_utils import send_with_ack

INSTRUMENTS = ["Power", "Temperature Sensor", "Pressure Sensor", "Wind Sensor"]

def diagnostics_client(mode, port, client_id):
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
            command = input("Enter diagnostics command ('d' for diagnostics, or 'q' to quit): ")
            if command.lower() == 'q':
                break
            elif command == 'd':
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:D_ACK_"):
                    print("Diagnostic Command acknowledged")
                    recieved = 0
                    while recieved < 4:
                        try:
                            data, _ = sock.recvfrom(1024)
                            valid, response = verify_message(data)
                            if valid:
                                parts = response.split(":", 1)
                                print(f"{parts[1]}")
                                recieved += 1
                        except socket.timeout:
                            print("Timeout waiting for diagnostics")
                else:
                    print("Failed to recieve ACK for diagnostic command.")
            else:
                print(f"{command} is not a recognized command.")
    finally:
        sock.close()
        print("Diagnostics Server closed")