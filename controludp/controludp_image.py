import socket
import os
import uuid
import hashlib
import time
from controludp_crypto import sign_message, verify_message
from controludp_utils import send_with_ack, flush_udp_socket
import platform

IMAGE_CHUNK_SIZE = 1024 # Image chunk size used
SEPARATOR = b"||"  # matches the server's separator
DFLT_IMG_QUALITY = 50 # Default image quality to request

# ------------------------------------------------------------------------------
# Function: receive_image
# ------------------------------------------------------------------------------
# Takes sock, attempts and client ID as argument. Receives a start packet letti-
# ng us know how many packets we will get. Receieve all packets until we get END
# packet signal. Receive the RTT and loss and reconstruct the jpeg based on the
# SEQ numbers transmitted by server.
# ------------------------------------------------------------------------------
def receive_image(sock, attempts, client_id):
    print(f"Requesting image... Client ID: {client_id}")
    image_chunks = {}
    total_packets = None
    retransmissions = 0
    average_rtt = 0
    try:
        # Wait for the START packet (expected format: "{client_id}:START:{total_packets}")
        # We NEED a start packet to begin the transfer, if this fails then abort.
        start_packet_timeout = 60
        deadline = time.time() + start_packet_timeout
        valid_start = False
        sock.settimeout(10)
        # While 60s has not elapsed waiting
        while not valid_start and time.time() < deadline:
            try:
                data, addr = sock.recvfrom(1024)
            except socket.timeout:
                print("Timeout waiting for start packet.")
                continue

            valid_dec, plain_decoded = verify_message(data)
            if not valid_dec:
                print("Invalid signature in start packet, ignoring.")
                continue

            parts = plain_decoded.split(":")
            if len(parts) >= 3 and parts[0] == client_id and parts[1] == "START":
                try:
                    # Parse the total packets
                    total_packets = int(parts[2])
                    print(f"Expecting {total_packets} packets.")
                    # A valid start has been found, break free next loop
                    valid_start = True
                    # Acknowledge start with client ID in ACK.
                    sock.sendto(sign_message(f"ACK:START:{client_id}"), addr)
                except Exception as e:
                    print(f"Error parsing start packet: {e}")
                    return False
            else:
                print("Ignoring unrelated packet while waiting for START.")
        
        # Receive data packets until END marker.
        while True:
            # Receive data from socket, chunk size and header
            packet, addr = sock.recvfrom(IMAGE_CHUNK_SIZE + 200)
            # Check for control messages with UUID prefix.
            valid_ctrl, plain_ctrl = verify_message(packet)
            if valid_ctrl and plain_ctrl.startswith(f"{client_id}:"):
                control_parts = plain_ctrl.split(":")
                control_type = control_parts[1] if len(control_parts) >= 2 else ""
                if control_type == "END":
                    print("Received END packet.")
                    sock.sendto(sign_message(f"ACK:END:{client_id}"), addr)
                    break
                elif control_type == "TRANSFER_ERROR":
                    print("Received TRANSFER_ERROR from server.")
                    return False
                else:
                    print(f"Ignoring control message: {plain_ctrl}")
                    continue

            # Otherwise, assume it's a data packet.
            if SEPARATOR not in packet:
                print("Packet missing separator, ignoring.")
                continue
            try:
                header, chunk = packet.split(SEPARATOR, 1)
            except Exception as e:
                print(f"Error splitting packet: {e}")
                continue
            if not header.startswith(b"DATA:"):
                print("Non-data packet received, ignoring.")
                continue
            try:
                header_str = header.decode(errors="replace").replace("DATA:", "")
            except Exception as e:
                print(f"Error decoding header: {e}")
                continue
            header_parts = header_str.split(":")
            if len(header_parts) >= 3 and header_parts[0] == "SEQ" and header_parts[2] == "CHK":
                try:
                    seq = int(header_parts[1])
                except ValueError:
                    print("Error converting sequence number.")
                    continue
                transmitted_checksum = header_parts[3] if len(header_parts) >= 4 else ""
                computed_checksum = hashlib.md5(chunk).hexdigest()
                if computed_checksum != transmitted_checksum:
                    print(f"Checksum mismatch for packet {seq}.")
                    continue
                image_chunks[seq] = chunk
                print(f"Received packet {seq}")
                ack_msg = sign_message(f"ACK:{seq}:{client_id}")
                sock.sendto(ack_msg, addr)
            else:
                print("Invalid header format, ignoring packet.")
        
        # Try to receive the LOSS packet
        loss_packet, addr = sock.recvfrom(1024)
        valid_loss, plain_loss = verify_message(loss_packet)
        if not valid_loss:
            print("Invalid signature in LOSS packet.")
            return False
        if plain_loss.startswith(f"{client_id}:LOSS:"):
            parts = plain_loss.split(":")
            if len(parts) >= 3:
                try:
                    retransmissions = int(parts[2])
                except Exception as e:
                    print(f"Error parsing LOSS packet: {e}")
                    return False
                print("Received LOSS packet.")
                sock.sendto(sign_message(f"ACK:LOSS:{client_id}"), addr)
            else:
                print("Invalid LOSS packet format.")
                return False
        else:
            print("Expected LOSS packet, got something else.")
            return False

        # Try to receieve the RTT packet
        rtt_packet, addr = sock.recvfrom(1024)
        valid_rtt, plain_rtt = verify_message(rtt_packet)
        if not valid_rtt:
            print("Invalid signature in RTT packet.")
            return False
        if plain_rtt.startswith(f"{client_id}:RTT:"):
            parts = plain_rtt.split(":")
            if len(parts) >= 3:
                try:
                    average_rtt = float(parts[2])
                except Exception as e:
                    print(f"Error parsing RTT packet: {e}")
                    return False
                print("Received RTT packet.")
                sock.sendto(sign_message(f"ACK:RTT:{client_id}"), addr)
            else:
                print("Invalid RTT packet format.")
                return False
        else:
            print("Expected RTT packet, got something else.")
            return False

        print(f"Average RTT for transfer was {average_rtt:.2f}")

        checksum_packet, addr = sock.recvfrom(1024)
        valid_checksum, plain_checksum = verify_message(checksum_packet)
        if not valid_checksum:
            print("Invalid signature in overall checksum packet.")
            return False

        if plain_checksum == f"{client_id}:TRANSFER_ERROR":
            print("Received TRANSFER_ERROR from server.")
            return False
        else:
            cs_parts = plain_checksum.split(":")
            if len(cs_parts) != 2 or cs_parts[0] != client_id:
                print("Overall checksum message format error.")
                return False
            received_overall_checksum = cs_parts[1]
            print(f"Received overall checksum: {received_overall_checksum}")
            sock.sendto(sign_message(f"ACK:CHECKSUM:{client_id}"), addr)
        
        if total_packets is None or len(image_chunks) != total_packets:
            print(f"Packet loss detected. Expected {total_packets}, got {len(image_chunks)}.")
            return False
        
        image_data = b"".join(image_chunks[i] for i in sorted(image_chunks.keys()))
        computed_overall_checksum = hashlib.md5(image_data).hexdigest()
        print(f"Computed overall checksum: {computed_overall_checksum}")
        
        if computed_overall_checksum == received_overall_checksum:
            print("Overall checksum match! Image data verified.")
            sock.sendto(sign_message(f"{client_id}:IMAGE_OK"), addr)
            artifacts_dir = "artifacts"
            os.makedirs(artifacts_dir, exist_ok=True)
            unique_id = uuid.uuid4().hex
            filepath = os.path.join(artifacts_dir, f"received_image_{unique_id}.jpg")
            if os.path.exists(filepath):
                os.remove(filepath)
            with open(filepath, "wb") as f:
                f.write(image_data)
            print(f"Image saved as {filepath}")
            print(f"Total retransmitted packets by server was {retransmissions}")
            return True
        else:
            print("Overall checksum mismatch! Requesting resend.")
            sock.sendto(sign_message(f"{client_id}:RESEND"), addr)
            return False
        
    except socket.timeout:
        print("Timeout receiving image.")
        return False
    except Exception as e:
        print(f"Error receiving image: {e}")
        return False

# ------------------------------------------------------------------------------
# Function: image_client
# ------------------------------------------------------------------------------
# Takes mode, port and client ID as argument. Allows the user to send commands 
# to the server requesting an image at a specific quality, uses receive_image to
# receive images.
# ------------------------------------------------------------------------------
def image_client(mode, port, client_id):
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
            command = input("Enter 'get_image' to receive an image, or 'q' to quit: ")
            if command.lower() == 'q':
                break

            quality = DFLT_IMG_QUALITY  # default image quality
            if command.startswith("get_image"):
                parts = command.split(":")
                if len(parts) == 2:
                    try:
                        quality = int(parts[1])
                    except ValueError:
                        print("Invalid quality value, defaulting to 100.")
                command = f"get_image:{quality}"

            # Sign the get_image command before sending it.
            full_command = sign_message(f"{client_id}:{command}")
            if not send_with_ack(sock, full_command, server_addr, f"ACK:TRANSFER_IMAGE:{client_id}"):
                continue

            if command.startswith("get_image"):
                attempts = 0
                max_attempts = 3
                while attempts < max_attempts:
                    if receive_image(sock, attempts, client_id):
                        break
                    attempts += 1
                    print(f"Resend requested. Attempt {attempts}/{max_attempts}")
                if attempts >= max_attempts:
                    print("Failed to receive a valid image after multiple attempts.")
            else:
                print(f"{command} is not a recognized command.")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()