import socket
import os
import uuid
import hashlib
import math
import io

from buggyudp_generate_image import generate_lunar_image
from buggyudp_generate_image import rover_prompt
from buggyudp_utils import send_with_ack, convert_png_to_jpeg, send_window, adjust_window_size
from buggyudp_crypto import sign_message, verify_message, generate_nonce

IMAGE_CHUNK_SIZE = 1024 # The size of each packet excluding header
SEPARATOR = b"||"  # used to split header from data
WINDOW_SIZE = 30  # Number of packets to send concurrently

# Track clients with their UUIDs
clients = {}

# Global variable to store the last successfully generated image path.
last_successful_image = None

# ------------------------------------------------------------------------------
# Function: image_send
# ------------------------------------------------------------------------------
# Takes in a socket, address, image path, client_id and quality as arguments for
# transfering a jpeg image. The passed image is re-encoded to jpeg format using 
# the specified quality. It is then split into chunks based on IMAGE_CHUNK_SIZE 
# and transmitted using a sliding window technique, sending WINDOW_SIZE number 
# of packets at a time. Also calculates and transmits the retransmissions and a-
# verage RTT for the transfer.
# ------------------------------------------------------------------------------
def image_send(sock, addr, image_path, client_id, quality):
    try:
        # Convert the jpeg and load it in as bytes
        jpeg_data = convert_png_to_jpeg(image_path, quality=quality)
        jpeg_size = len(jpeg_data)
        stream = io.BytesIO(jpeg_data)

        # Calculate the number of packets to be send
        total_packets = math.ceil(jpeg_size / IMAGE_CHUNK_SIZE)

        # For calculating RTT and retransmissions
        retransmissions = [0]
        average_rtt = [0.0]

        # Overall MD5
        overall_md5 = hashlib.md5()

        # Send and wait for start packet to be aknowledged, letting receiver know how many packets
        start_packet = sign_message(f"{client_id}:START:{total_packets}")
        if not send_with_ack(sock, start_packet, addr, f"ACK:START:{client_id}"):
            print(f"Failed to receive ACK for START packet from {client_id}.")
            # Image transfer failed, client didn't respond
            return False

        # For storing packets
        packets = {}
        seq = 1
        # Load the chunks into packets
        while True:
            # Read chunk size of data
            chunk = stream.read(IMAGE_CHUNK_SIZE)
            if not chunk:
                break
            # Update MD5
            overall_md5.update(chunk)
            # Calculate MD5 of packet
            packet_checksum = hashlib.md5(chunk).hexdigest()
            # Append the SEQ number for reconstruction and checksum
            header = f"DATA:SEQ:{seq}:CHK:{packet_checksum}:"
            # Combine the header, seperator, and data
            packets[seq] = header.encode() + SEPARATOR + chunk
            # Increment the SEQ number
            seq += 1

        # Send the packets using send_window function, send batches of WINDOW_SIZE
        if not send_window(sock, addr, packets, WINDOW_SIZE, retransmissions, client_id, average_rtt):
            print(f"Sliding window transmission failed for {client_id}. Sending TRANSFER_ERROR.")
            # Sliding window experienced some failure, communicate TRANSFER_ERROR
            error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
            sock.sendto(error_msg, addr)
            # Image send failed
            return False

        # Send END packet
        if not send_with_ack(sock, sign_message(f"{client_id}:END"), addr, f"ACK:END:{client_id}"):
            print(f"Failed to receive ACK for END packet from {client_id}.")
            # Some unexpected failure has occured, communicate TRANSFER_ERROR
            error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
            sock.sendto(error_msg, addr)
            # Image send failed
            return False
        
        # Send LOSS packet
        if not send_with_ack(sock, sign_message(f"{client_id}:LOSS:{retransmissions[0]}"), addr, f"ACK:LOSS:{client_id}"):
            print(f"Failed to receive ACK for LOSS packet from {client_id}.")
            # Some unexpected failure has occured, communicate TRANSFER_ERROR
            error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
            sock.sendto(error_msg, addr)
            # Image send failed
            return False

        # Calculate the average RTT
        final_average_rtt = average_rtt[0] / total_packets

        # Send RTT packet
        if not send_with_ack(sock, sign_message(f"{client_id}:RTT:{final_average_rtt}"), addr, f"ACK:RTT:{client_id}"):
            print(f"Failed to receive ACK for RTT packet from {client_id}.")
            # Some unexpected failure has occured, communicate TRANSFER_ERROR
            error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
            sock.sendto(error_msg, addr)
            # Image send failed
            return False
        
        # Compute and send overall checksum
        overall_checksum = overall_md5.hexdigest()
        if not send_with_ack(sock, sign_message(f"{client_id}:{overall_checksum}"), addr, f"ACK:CHECKSUM:{client_id}"):
            print(f"Failed to receive ACK for checksum packet from {client_id}.")
            # Some unexpected failure has occured, communicate TRANSFER_ERROR
            error_msg = sign_message(f"{client_id}:TRANSFER_ERROR")
            sock.sendto(error_msg, addr)
            # Image send failed
            return False

        # Print general information
        print(f"Sent image with checksum {overall_checksum} to {client_id}, total packets: {total_packets}")
        print(f"Total retransmissions for {client_id}: {retransmissions[0]}")
        print(f"Average RTT for {client_id} was {final_average_rtt:.2f}")
        # Image send succeeded
        return True
    # Handle exceptions
    except Exception as e:
        print(f"Error in image_send for {client_id}: {e}")
        return False

# ------------------------------------------------------------------------------
# Function: image_server
# ------------------------------------------------------------------------------
# Takes in a host address (mode), port and authenticated address and client. Li-
# stens for messages, only accepting from the authenticated client and address.
# If receives a get_image command will call image_send, if receives a GOODBYE t-
# hen close the server.
# ------------------------------------------------------------------------------
def image_server(mode, port, auth_client_id, auth_addr, BUGGY_X_COOD, BUGGY_Y_COOD):
    # Save the last successful image
    global last_successful_image

    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))

    # Directory to save photos
    artifacts_dir = "artifacts"
    os.makedirs(artifacts_dir, exist_ok=True)

    try:
        while True:
            # Try to receive data from socket
            try:
                data, addr = sock.recvfrom(1024)
            except Exception as e:
                print(f"Error receiving command: {e}")
                continue

            # If address we received doesn't match auth then reject
            if addr[0] != auth_addr[0]:
                print(f"Received message from wrong IP {addr}, expected {auth_addr}. Possible spoofing attempt.")
                continue
            
            # Decode the message if addr is valid
            valid, plain_message = verify_message(data)
            if not valid:
                print("Received message with invalid signature, ignoring.")
                continue

            # Split the message to get client_id and command
            parts = plain_message.split(":", 1)
            if len(parts) < 2:
                print(f"Invalid message received: {plain_message}")
                continue

            # ClientID and command
            client_id, command = parts

            # Validate client ID
            if client_id != auth_client_id:
                print(f"ClientID not authenticated, ignoring message from {addr}.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            # If command is goodbye, shut down server
            if command == "GOODBYE":
                sock.sendto(sign_message(f"{client_id}:GOODBYE_ACK"), addr)
                print(f"Client {client_id} said goodbye and disconnected on port {port}")
                break

            # Print received command and client_id and addr
            print(f"Received command '{command}' from {client_id} at {addr}")

            # If we have a get_image command
            if command.startswith("get_image:"):
                _, quality_str = command.split(":")
                quality = int(quality_str)
                unique_id = uuid.uuid4().hex
                image_filename = f"lunar_image_{unique_id}.png"
                image_path = os.path.join(artifacts_dir, image_filename)

                # Aknowledge the request to transfer
                ack_transfer = sign_message(f"ACK:TRANSFER_IMAGE:{client_id}")
                sock.sendto(ack_transfer, addr)

                if os.path.exists(image_path):
                    os.remove(image_path)
                
                # Generate the image, if fail use last or TRANSFER_ERROR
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

                # Try and send the image three times
                resend_attempts = 0
                max_resend_attempts = 3
                while resend_attempts < max_resend_attempts:
                    print(f"Sending image to {client_id}...")
                    if not image_send(sock, addr, generated_path, client_id, quality):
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
