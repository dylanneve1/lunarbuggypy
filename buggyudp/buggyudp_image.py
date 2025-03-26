import socket
import os
import uuid
import hashlib
import math
import io
import time
from buggyudp_generate_image import generate_lunar_image
from buggyudp_generate_image import rover_prompt
from buggyudp_utils import send_with_ack, convert_png_to_jpeg, adjust_window_size
from buggyudp_crypto import verify_client_id  # New: crypto verification

IMAGE_CHUNK_SIZE = 1024
SEPARATOR = b"||"  # used to split header from data
WINDOW_SIZE = 30  # Number of packets to send concurrently

# Track clients with their UUIDs
clients = {}

# Global variable to store the last successfully generated image path.
last_successful_image = None

def send_window(sock, addr, packets, window_size, retransmissions, client_id, average_rtt, max_retries=10, ack_timeout=3):
    """
    Sends packets using a sliding window protocol. ACKs may arrive out-of-order.
    Only unacknowledged packets in the current window are resent.
    Returns True if all packets are acknowledged; otherwise, returns False.
    
    retransmissions is a mutable one-element list so that its value can be updated.
    """
    acked = set()
    retries = {seq: 0 for seq in packets.keys()}
    total_packets = len(packets)
    
    estimated_rtt = 100  # Initial estimate in milliseconds

    while len(acked) < total_packets:
        # Build current window: select up to window_size unacknowledged packets (lowest seq first)
        window = [seq for seq in sorted(packets.keys()) if seq not in acked][:window_size]
        
        # Send each unacknowledged packet in the window.
        send_times = {}  # Track send timestamps for RTT calculations
        for seq in window:
            try:
                send_times[seq] = time.time()
                sock.sendto(packets[seq], addr)
                print(f"Sent packet {seq} to {client_id} (retry {retries[seq]})")
            except Exception as e:
                print(f"Error sending packet {seq} to {client_id}: {e}")
        
        # Wait for ACKs for these packets until timeout.
        sock.settimeout(ack_timeout)
        try:
            while True:
                try:
                    ack, _ = sock.recvfrom(1024)
                except socket.timeout:
                    break  # exit inner loop on timeout
                try:
                    ack_msg = ack.decode().strip()
                except UnicodeDecodeError as ude:
                    print(f"Unicode decode error for ACK: {ude}")
                    continue

                if ack_msg.startswith("ACK:"):
                    try:
                        parts = ack_msg.split(":")
                        if len(parts) == 3 and parts[2] == client_id:
                            seq_ack = int(parts[1])
                            if seq_ack in packets and seq_ack not in acked:
                                acked.add(seq_ack)

                                # Calculate RTT
                                if seq_ack in send_times:
                                    rtt = (time.time() - send_times[seq_ack]) * 1000  # Convert to ms
                                    average_rtt[0] += rtt
                                    estimated_rtt = rtt  # Just update it with last good value
                                    print(f"Received ACK for packet {seq_ack} from {client_id}, RTT: {rtt:.2f}ms")
                        else:
                            print(f"Received unknown ACK: {ack_msg}")
                    except Exception as e:
                        print("Error parsing ACK:", e)

                if all(seq in acked for seq in window):
                    break
        except Exception as e:
            print(f"Error during ACK receiving for {client_id}: {e}")
        finally:
            sock.settimeout(None)

        # Handle retransmissions
        for seq in window:
            if seq not in acked:
                retransmissions[0] += 1
                retries[seq] += 1
                print(f"Packet {seq} did not receive ACK, retry {retries[seq]} (Client: {client_id})")
                if retries[seq] >= max_retries:
                    print(f"Packet {seq} failed after {max_retries} retries for {client_id}.")
                    return False

        # Adjust window size dynamically
        loss_rate = (retransmissions[0] / total_packets) * 100
        window_size = adjust_window_size(window_size, estimated_rtt, loss_rate)
        print(f"Adjusted window size: {window_size}, Estimated RTT: {estimated_rtt:.2f}ms")

    return True

def image_send(sock, addr, image_path, client_id):
    try:
        jpeg_data = convert_png_to_jpeg(image_path, quality=75)
        jpeg_size = len(jpeg_data)
        stream = io.BytesIO(jpeg_data)

        total_packets = math.ceil(jpeg_size / IMAGE_CHUNK_SIZE)
        retransmissions = [0]  # use a list so updates in send_window are visible
        average_rtt = [0.0]
        overall_md5 = hashlib.md5()

        # Send START packet
        start_packet = f"{client_id}:START:{total_packets}".encode()
        if not send_with_ack(sock, start_packet, addr, f"ACK:START:{client_id}"):
            print(f"Failed to receive ACK for START packet from {client_id}.")
            return False

        packets = {}
        seq = 1
        while True:
            chunk = stream.read(IMAGE_CHUNK_SIZE)
            if not chunk:
                break
            overall_md5.update(chunk)
            packet_checksum = hashlib.md5(chunk).hexdigest()
            header = f"DATA:SEQ:{seq}:CHK:{packet_checksum}:".encode()
            packets[seq] = header + SEPARATOR + chunk
            seq += 1

        if not send_window(sock, addr, packets, WINDOW_SIZE, retransmissions, client_id, average_rtt):
            print(f"Sliding window transmission failed for {client_id}. Sending TRANSFER_ERROR.")
            sock.sendto(f"{client_id}:TRANSFER_ERROR".encode(), addr)
            return False

        # Send END packet
        if not send_with_ack(sock, f"{client_id}:END".encode(), addr, f"ACK:END:{client_id}"):
            print(f"Failed to receive ACK for END packet from {client_id}.")
            return False
        
        # Send LOSS packet
        if not send_with_ack(sock, f"{client_id}:LOSS:{retransmissions[0]}".encode(), addr, f"ACK:LOSS:{client_id}"):
            print(f"Failed to receive ACK for LOSS packet from {client_id}.")
            return False

        # Calculate the average RTT
        final_average_rtt = average_rtt[0] / total_packets

        # Send RTT packet
        if not send_with_ack(sock, f"{client_id}:RTT:{final_average_rtt}".encode(), addr, f"ACK:RTT:{client_id}"):
            print(f"Failed to receive ACK for RTT packet from {client_id}.")
            return False
        
        # Send overall checksum
        overall_checksum = overall_md5.hexdigest()
        if not send_with_ack(sock, f"{client_id}:{overall_checksum}".encode(), addr, f"ACK:CHECKSUM:{client_id}"):
            print(f"Failed to receive ACK for checksum packet from {client_id}.")
            return False

        print(f"Sent image with checksum {overall_checksum} to {client_id}, total packets: {total_packets}")
        print(f"Total retransmissions for {client_id}: {retransmissions[0]}")
        print(f"Average RTT for {client_id} was {final_average_rtt:.2f}")
        return True
    except Exception as e:
        print(f"Error in image_send for {client_id}: {e}")
        return False

def image_server(mode):
    global last_successful_image

    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    port = 6000

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))
    print("UDP Image Server started on port", port)

    artifacts_dir = "artifacts"
    os.makedirs(artifacts_dir, exist_ok=True)

    try:
        while True:
            try:
                data, addr = sock.recvfrom(1024)
            except Exception as e:
                print(f"Error receiving command: {e}")
                continue
            
            message = data.decode().strip()
            parts = message.split(":", 1)
            
            if len(parts) < 2:
                print(f"Invalid message received: {message}")
                continue

            client_id, command = parts
            # New: Verify the secure client id using crypto module.
            if not verify_client_id(client_id):
                print(f"Unauthorized client: {client_id} from {addr}")
                sock.sendto("AUTH_FAIL".encode(), addr)
                continue

            print(f"Received command '{command}' from {client_id} at {addr}")

            if client_id not in clients:
                clients[client_id] = addr
                print(f"New client registered: {client_id}")

            if command == "get_image":
                unique_id = uuid.uuid4().hex
                image_filename = f"lunar_image_{unique_id}.png"
                image_path = os.path.join(artifacts_dir, image_filename)

                sock.sendto(f"ACK:TRANSFER_IMAGE:{client_id}".encode(), addr)

                if os.path.exists(image_path):
                    os.remove(image_path)
                
                # Attempt to generate a new image.
                try:
                    generated_path = generate_lunar_image(image_path, rover_prompt)
                except Exception as e:
                    print(f"Image generation failed with exception: {e}")
                    generated_path = None
                if generated_path is None:
                    # If generation fails, try to resend the last successful image.
                    if last_successful_image is not None:
                        print(f"Image generation failed for {client_id}, resending last successful image: {last_successful_image}")
                        generated_path = last_successful_image
                    else:
                        print(f"Image generation failed for {client_id} and no last successful image available.")
                        sock.sendto(f"{client_id}:TRANSFER_ERROR".encode(), addr)
                        continue
                else:
                    last_successful_image = generated_path

                resend_attempts = 0
                max_resend_attempts = 3
                while resend_attempts < max_resend_attempts:
                    print(f"Sending image to {client_id}...")
                    if not image_send(sock, addr, generated_path, client_id):
                        print(f"Image send failed for {client_id}. Sending TRANSFER_ERROR.")
                        sock.sendto(f"{client_id}:TRANSFER_ERROR".encode(), addr)
                        resend_attempts += 1
                        continue

                    sock.settimeout(60)
                    try:
                        resp, _ = sock.recvfrom(1024)
                        resp_msg = resp.decode().strip()
                        if resp_msg == f"{client_id}:RESEND":
                            print(f"Client {client_id} requested a resend.")
                            resend_attempts += 1
                        elif resp_msg == f"{client_id}:IMAGE_OK":
                            print(f"Client {client_id} confirmed successful image receipt.")
                            break
                        else:
                            print(f"Received unknown response from {client_id}: {resp_msg}")
                            break
                    except socket.timeout:
                        print(f"No final confirmation from {client_id}. Assuming image received successfully.")
                        break
                    except Exception as e:
                        print(f"Error receiving final confirmation from {client_id}: {e}")
                        break
                    finally:
                        sock.settimeout(None)

                if resend_attempts >= max_resend_attempts:
                    print(f"Max resend attempts reached for {client_id}. Aborting image transfer.")

    except Exception as e:
        print(f"Server error: {e}")
    finally:
        sock.close()
        print("Image Server closed.")
