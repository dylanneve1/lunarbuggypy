import socket
from controludp_crypto import sign_message
from controludp_utils import send_with_ack, verify_message, flush_udp_socket
import platform

# ------------------------------------------------------------------------------
# Function: sample_client
# ------------------------------------------------------------------------------
# Takes mode, port and client ID as argument. Allows the user to send commands 
# related to the soil and radiation sampling.
# ------------------------------------------------------------------------------
def sample_client(mode, port, client_id):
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

    # Units to display for each sample type
    units = {
        "soil": "g/cm³",
        "radiation": "µSv/h"
    }

    try:
        while True:
            if not is_windows:
                try:
                    flush_udp_socket(sock)
                except Exception as flush_err:
                    print(f"Warning: Error during socket flush: {flush_err}")
                    pass
            command = input("Enter sample command ('soil' for soil sample, 'radiation' for radiation sample, 'sample_log' for sample log, or 'q' to quit): ")
            if command.lower() == 'q':
                break
            if command in ("soil", "radiation"):
                full_command = f"{client_id}:{command}"
                expected_ack = f"{client_id}:{command.upper()}_ACK"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=expected_ack):
                    print("Command acknowledged.")
                else:
                    print("Failed to receive ACK for command.")

            elif command == "sample_log":
                full_command = f"{client_id}:{command}"
                if send_with_ack(sock, sign_message(full_command), server_addr, expected_ack=f"{client_id}:{command.upper()}_ACK"):
                    print("Command acknowledged.")
                else:
                    print("Failed to receive ACK for command.")

                try:
                    data, _ = sock.recvfrom(2048)
                    valid, response = verify_message(data)

                    if valid and response.startswith(f"{client_id}:SAMPLES:"):
                        print("Soil and Radiation Data:")
                        samples_gross = response.split(":", 2)[2]

                        for sample_group in samples_gross.split(";"):
                            if "=" in sample_group:
                                sample_type, entries = sample_group.split("=")
                                unit = units.get(sample_type, "")
                                print(f"{sample_type.capitalize()} samples:")
                                if not entries:
                                    print("  - No Entries Recorded.")
                                    continue
                                for sample in entries.split("$"):
                                    params = sample.split("@")
                                    if len(params) == 3:
                                        data_val, timestamp, coords = params
                                        x_coord, y_coord = coords.split(",")
                                        print(f"  - {data_val:<6} {unit} at {timestamp} (position: X = {x_coord}, Y = {y_coord})")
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
