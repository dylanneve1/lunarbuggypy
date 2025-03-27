import socket
import os
import uuid
import hashlib
import time
from controludp_crypto import generate_secure_client_id  # New: secure client ID generation
from controludp_utils import send_with_ack

IMAGE_CHUNK_SIZE = 1024
SEPARATOR = b"||"  # matches the server's separator

def receive_image(sock, attempts, client_id):
    print(f"Requesting image... Client ID: {client_id}")
    image_chunks = {}
    total_packets = None
    retransmissions = 0
    average_rtt = 0
    try:
        # Wait for the START packet (expected format: "{client_id}:START:{total_packets}")
        start_packet_timeout = 60
        deadline = time.time() + start_packet_timeout
        valid_start = False
        while not valid_start and time.time() < deadline:
            try:
                data, addr = sock.recvfrom(1024)
            except socket.timeout:
                print("Timeout waiting for start packet.")
                return False
            try:
                decoded = data.decode()
            except Exception as e:
                print(f"Error decoding start packet: {e}")
                continue

            parts = decoded.split(":")
            if len(parts) >= 3 and parts[0] == client_id and parts[1] == "START":
                try:
                    total_packets = int(parts[2])
                    print(f"Expecting {total_packets} packets.")
                    valid_start = True
                    # Acknowledge start with client ID in ACK.
                    sock.sendto(f"ACK:START:{client_id}".encode(), addr)
                except Exception as e:
                    print(f"Error parsing start packet: {e}")
                    return False
            else:
                print("Ignoring unrelated packet while waiting for START.")
        
        # Receive data packets until END marker.
        while True:
            packet, addr = sock.recvfrom(IMAGE_CHUNK_SIZE + 200)
            try:
                decoded = packet.decode()
            except UnicodeDecodeError:
                decoded = ""
            # Check for control messages with UUID prefix.
            if decoded.startswith(f"{client_id}:"):
                control_parts = decoded.split(":", 2)
                control_type = control_parts[1] if len(control_parts) >= 2 else ""
                if control_type == "END":
                    print("Received END packet.")
                    sock.sendto(f"ACK:END:{client_id}".encode(), addr)
                    break
                elif control_type == "TRANSFER_ERROR":
                    print("Received TRANSFER_ERROR from server.")
                    return False
                else:
                    # Ignore any other control messages during data transmission.
                    print(f"Ignoring control message: {decoded}")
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
            # Data packets should start with "DATA:".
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
                    continue  # do not ACK so that sender will resend
                image_chunks[seq] = chunk
                print(f"Received packet {seq}")
                ack_msg = f"ACK:{seq}:{client_id}".encode()
                sock.sendto(ack_msg, addr)
            else:
                print("Invalid header format, ignoring packet.")
        
        # Now receive LOSS packet.
        loss_packet, addr = sock.recvfrom(1024)
        try:
            decoded_loss = loss_packet.decode().strip()
        except Exception as e:
            print(f"Error decoding LOSS packet: {e}")
            return False
        if decoded_loss.startswith(f"{client_id}:LOSS:"):
            parts = decoded_loss.split(":")
            if len(parts) >= 3:
                try:
                    retransmissions = int(parts[2])
                except Exception as e:
                    print(f"Error parsing LOSS packet: {e}")
                    return False
                print("Received LOSS packet.")
                sock.sendto(f"ACK:LOSS:{client_id}".encode(), addr)
            else:
                print("Invalid LOSS packet format.")
                return False
        else:
            print("Expected LOSS packet, got something else.")
            return False

        # Now receive RTT packet.
        rtt_packet, addr = sock.recvfrom(1024)
        try:
            decoded_rtt = rtt_packet.decode().strip()
        except Exception as e:
            print(f"Error decoding RTT packet: {e}")
            return False
        if decoded_rtt.startswith(f"{client_id}:RTT:"):
            parts = decoded_rtt.split(":")
            if len(parts) >= 3:
                try:
                    average_rtt = float(parts[2])
                except Exception as e:
                    print(f"Error parsing RTT packet: {e}")
                    return False
                print("Received RTT packet.")
                sock.sendto(f"ACK:RTT:{client_id}".encode(), addr)
            else:
                print("Invalid RTT packet format.")
                return False
        else:
            print("Expected RTT packet, got something else.")
            return False

        print(f"Average RTT for transfer was {average_rtt:.2f}")

        # Now receive overall checksum.
        checksum_packet, addr = sock.recvfrom(1024)
        try:
            decoded_checksum = checksum_packet.decode().strip()
        except Exception as e:
            print(f"Error decoding overall checksum: {e}")
            return False

        if decoded_checksum == f"{client_id}:TRANSFER_ERROR":
            print("Received TRANSFER_ERROR from server.")
            return False
        else:
            # Expected format: "{client_id}:{overall_checksum}"
            cs_parts = decoded_checksum.split(":")
            if len(cs_parts) != 2 or cs_parts[0] != client_id:
                print("Overall checksum message format error.")
                return False
            received_overall_checksum = cs_parts[1]
            print(f"Received overall checksum: {received_overall_checksum}")
            sock.sendto(f"ACK:CHECKSUM:{client_id}".encode(), addr)
        
        if total_packets is None or len(image_chunks) != total_packets:
            print(f"Packet loss detected. Expected {total_packets}, got {len(image_chunks)}.")
            return False
        
        # Reassemble image in order.
        image_data = b"".join(image_chunks[i] for i in sorted(image_chunks.keys()))
        computed_overall_checksum = hashlib.md5(image_data).hexdigest()
        print(f"Computed overall checksum: {computed_overall_checksum}")
        
        if computed_overall_checksum == received_overall_checksum:
            print("Overall checksum match! Image data verified.")
            # Final confirmation using UUID
            sock.sendto(f"{client_id}:IMAGE_OK".encode(), addr)
            # Save image.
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
            sock.sendto(f"{client_id}:RESEND".encode(), addr)
            return False
        
    except socket.timeout:
        print("Timeout receiving image.")
        return False
    except Exception as e:
        print(f"Error receiving image: {e}")
        return False

def image_client(mode):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()
    port = 6000
    server_addr = (host, port)
    
    # Use secure hashed client ID instead of a random UUID.
    client_id = generate_secure_client_id()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(60)
    
    try:
        while True:
            command = input("Enter 'get_image' to receive an image, or 'q' to quit: ")
            if command.lower() == 'q':
                break
            # Send command with client_id prefix
            full_command = f"{client_id}:{command}"
            if not send_with_ack(sock, full_command.encode(), server_addr, f"ACK:TRANSFER_IMAGE:{client_id}"):
                continue

            if command == "get_image":
                attempts = 0
                max_attempts = 3
                while attempts < max_attempts:
                    if receive_image(sock, attempts, client_id):
                        break
                    attempts += 1
                    print(f"Resend requested. Attempt {attempts}/{max_attempts}")
                if attempts >= max_attempts:
                    print("Failed to receive a valid image after multiple attempts.")
    except Exception as e:
        print(f"Client error: {e}")
    finally:
        sock.close()
