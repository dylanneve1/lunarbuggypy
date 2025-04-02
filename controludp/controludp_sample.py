import socket
from controludp_crypto import sign_message
from controludp_utils import send_with_ack, verify_message, flush_udp_socket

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
            # Flush the socket in case of any garbage data before next command
            flush_udp_socket(sock)
            command = input("Enter sample command ('soil' for soil sample, 'air' for air sample, 'sample log' for sample log, or 'q' to quit): ")
            if command.lower() == 'q':
                break
            if command in ("soil", "air"):
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:{command.upper()}_ACK"):
                    print("Command acknowledged.")
                else:
                    print("Failed to receive ACK for command.")

            # Function to ask the buggy to send all of the collected samples
            elif command == "sample_log":
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack = f"{client_id}:{command.upper()}_ACK"):
                    print("Command acknowledged.")
                else:
                    print("Failed to receive ACK for command.")

                try:
                    data, _= sock.recvfrom(2048)
                    valid, response = verify_message(data)

                    if valid and response.startswith(f"{client_id}:SAMPLES:"):
                        print(f"Soil and Air Data:")
                        samples_gross = response.split(":", 2)[2] 

                        # Separate the sample types
                        for sample_group in samples_gross.split(";"):
                            if "=" in sample_group:
                                sample_type, entries = sample_group.split("=")
                                print(f"{sample_type.capitalize()} samples:")
                                if not entries:
                                    print("  - No Entries Recorded.")
                                    continue
                                # Separate the data
                                for sample in entries.split("$"):
                                    params = sample.split("@")
                                    if len(params) == 3:
                                        data, timestamp, coords = params
                                        x_coord, y_coord = coords.split(",")
                                        print(f"  - {data:<3} at {timestamp} (position: X = {x_coord}, Y = {y_coord})")
                                    else:
                                        print(f"  - {sample} (invalid format)")                                       
                                    
                    else: 
                        print("Invalid or unexpected sample response.")
                except socket.timeout:
                    print("Timed out waiting for sample data.")
            else:
                print(f"{command} is not a recognized command")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()
