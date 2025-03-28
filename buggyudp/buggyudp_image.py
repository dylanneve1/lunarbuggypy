import socket
import os
import uuid
import hashlib
import math
import io
import time
from buggyudp_generate_image import generate_lunar_image
from buggyudp_generate_image import rover_prompt
from buggyudp_utils import send_with_ack, convert_png_to_jpeg, send_window, adjust_window_size
from buggyudp_crypto import sign_message, verify_message, generate_nonce

IMAGE_CHUNK_SIZE = 1024
SEPARATOR = b"||"  # used to split header from data
WINDOW_SIZE = 30  # Number of packets to send concurrently

# Track clients with their UUIDs
clients = {}

# Global variable to store the last successfully generated image path.
last_successful_image = None

def image_send(sock, addr, image_path, client_id):
    try:
        jpeg_data = convert_png_to_jpeg(image_path, quality=50)
        jpeg_size = len(jpeg_data)
        stream = io.BytesIO(jpeg_data)

        total_packets = math.ceil(jpeg_size / IMAGE_CHUNK_SIZE)
        retransmissions = [0]
        average_rtt = [0.0]
        overall_md5 = hashlib.md5()

        start_packet = sign_message(f"{client_id}:START:{total_packets}")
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
            header = f"DATA:SEQ:{seq}:CHK:{packet_checksum}:"
            packets[seq] = header.encode() + SEPARATOR + chunk
            seq += 1

        # Send windows using send_window in utils
        if not send_window(sock, addr, packets, WINDOW_SIZE, retransmissions, client_id, average_rtt):
            print(f"Sliding window transmission failed for {client_id}. Sending TRANSFER_ERROR.")
            error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
            sock.sendto(error_msg, addr)
            return False

        # Send END packet
        if not send_with_ack(sock, sign_message(f"{client_id}:END"), addr, f"ACK:END:{client_id}"):
            print(f"Failed to receive ACK for END packet from {client_id}.")
            return False
        
        # Send LOSS packet
        if not send_with_ack(sock, sign_message(f"{client_id}:LOSS:{retransmissions[0]}"), addr, f"ACK:LOSS:{client_id}"):
            print(f"Failed to receive ACK for LOSS packet from {client_id}.")
            return False

        # Calculate the average RTT
        final_average_rtt = average_rtt[0] / total_packets

        # Send RTT packet
        if not send_with_ack(sock, sign_message(f"{client_id}:RTT:{final_average_rtt}"), addr, f"ACK:RTT:{client_id}"):
            print(f"Failed to receive ACK for RTT packet from {client_id}.")
            return False
        
        # Compute and send overall checksum
        overall_checksum = overall_md5.hexdigest()
        if not send_with_ack(sock, sign_message(f"{client_id}:{overall_checksum}"), addr, f"ACK:CHECKSUM:{client_id}"):
            print(f"Failed to receive ACK for checksum packet from {client_id}.")
            return False

        # Print general information
        print(f"Sent image with checksum {overall_checksum} to {client_id}, total packets: {total_packets}")
        print(f"Total retransmissions for {client_id}: {retransmissions[0]}")
        print(f"Average RTT for {client_id} was {final_average_rtt:.2f}")
        return True
    except Exception as e:
        print(f"Error in image_send for {client_id}: {e}")
        return False

def image_server(mode, port):
    global last_successful_image
    clients = set()
    client_ip_map = {}

    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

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
            
            valid, plain_message = verify_message(data)
            if not valid:
                print("Received message with invalid signature, ignoring.")
                continue

            parts = plain_message.split(":", 1)
            if len(parts) < 2:
                print(f"Invalid message received: {plain_message}")
                continue

            client_id, command = parts

            # Handle handshake
            if command == "HANDSHAKE":
                print(f"Received handshake from {client_id} at {addr}")
                nonce = generate_nonce()
                handshake_ack = sign_message(f"{client_id}:HANDSHAKE_ACK:{nonce}")
                sock.sendto(handshake_ack, addr)

                try:
                    data, addr = sock.recvfrom(1024)
                    valid, plain_message = verify_message(data)
                    if not valid:
                        print("Received message with invalid signature, ignoring.")
                        continue

                    parts = plain_message.split(":")
                    if len(parts) < 3:
                        print("Invalid message format in handshake response, ignoring.")
                        continue

                    response_id, response_type, response_nonce = parts
                    if response_id != client_id or response_type != "NONCE_RESPONSE" or response_nonce != nonce:
                        print("Nonce mismatch or client ID mismatch, handshake failed.")
                        continue

                    print(f"Client {client_id} successfully authenticated via nonce challenge.")
                    clients.add(client_id)
                    client_ip_map[client_id] = addr
                    handshake_success = sign_message(f"{client_id}:HANDSHAKE_SUCCESS")
                    sock.sendto(handshake_success, addr)
                    continue  # Exit to wait for next message after handshake

                except socket.timeout:
                    print("Timeout waiting for client handshake response.")
                    continue

            if client_id not in clients:
                print(f"ClientID not authenticated, ignoring message from {addr}.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            expected_addr = client_ip_map.get(client_id)
            if expected_addr != addr:
                print(f"Client ID {client_id} sent message from wrong IP {addr}, expected {expected_addr}. Possible spoofing attempt.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            if command == "GOODBYE":
                sock.sendto(sign_message(f"{client_id}:GOODBYE_ACK"), addr)
                print(f"Client {client_id} said goodbye and disconnected on port {port}")
                clients.remove(client_id)

            print(f"Received command '{command}' from {client_id} at {addr}")

            if command == "get_image":
                unique_id = uuid.uuid4().hex
                image_filename = f"lunar_image_{unique_id}.png"
                image_path = os.path.join(artifacts_dir, image_filename)

                ack_transfer = sign_message(f"ACK:TRANSFER_IMAGE:{client_id}")
                sock.sendto(ack_transfer, addr)

                if os.path.exists(image_path):
                    os.remove(image_path)
                
                try:
                    generated_path = generate_lunar_image(image_path, rover_prompt)
                except Exception as e:
                    print(f"Image generation failed with exception: {e}")
                    generated_path = None
                if generated_path is None:
                    if last_successful_image is not None:
                        print(f"Image generation failed for {client_id}, resending last successful image: {last_successful_image}")
                        generated_path = last_successful_image
                    else:
                        print(f"Image generation failed for {client_id} and no last successful image available.")
                        error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
                        sock.sendto(error_msg, addr)
                        continue
                else:
                    last_successful_image = generated_path

                resend_attempts = 0
                max_resend_attempts = 3
                while resend_attempts < max_resend_attempts:
                    print(f"Sending image to {client_id}...")
                    if not image_send(sock, addr, generated_path, client_id):
                        error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
                        sock.sendto(error_msg, addr)
                        resend_attempts += 1
                        continue

                    sock.settimeout(60)
                    try:
                        resp, _ = sock.recvfrom(1024)
                        valid_resp, resp_plain = verify_message(resp.strip())
                        if not valid_resp:
                            print("Received response with invalid signature.")
                            break
                        if resp_plain == f"{client_id}:RESEND":
                            print(f"Client {client_id} requested a resend.")
                            resend_attempts += 1
                        elif resp_plain == f"{client_id}:IMAGE_OK":
                            print(f"Client {client_id} confirmed successful image receipt.")
                            break
                        else:
                            print(f"Received unknown response from {client_id}: {resp_plain}")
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
