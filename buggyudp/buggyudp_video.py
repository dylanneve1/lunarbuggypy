import socket
import math
import cv2
import time
from buggyudp_crypto import sign_message, verify_message

VIDEO_CHUNK_SIZE = 1024      # Size of each video data packet (excluding header)
SEPARATOR = b"||VID||"       # Separator between header and data

# ------------------------------------------------------------------------------
# Function: video_frame_send
# ------------------------------------------------------------------------------
# Blasts a video frame at client, fire and forget. Sends redundant packets at a
# rate of 2 extra for each packet.
# ------------------------------------------------------------------------------
def video_frame_send(sock, client_addr, client_id, frame_id, frame_data):
    """
    Splits the JPEG-encoded frame data into chunks and sends each packet three times for redundancy.
    Each packet is prefixed with a header in the format "frame_id:seq/total" + SEPARATOR.
    """
    try:
        image_size = len(frame_data)
        total_packets = math.ceil(image_size / VIDEO_CHUNK_SIZE)
        print(f"[+] Sending frame {frame_id} with {total_packets} packets")
        
        for seq in range(1, total_packets + 1):
            chunk_start = (seq - 1) * VIDEO_CHUNK_SIZE
            chunk_end = chunk_start + VIDEO_CHUNK_SIZE
            chunk = frame_data[chunk_start:chunk_end]
            header = f"{frame_id}:{seq}/{total_packets}".encode() + SEPARATOR
            packet = header + chunk
            # Send each packet three times for redundancy.
            for _ in range(3):
                sock.sendto(packet, client_addr)
        return True
    except Exception as e:
        print(f"[!] Error in video_frame_send for {client_id}: {e}")
        return False

# ------------------------------------------------------------------------------
# Function: video_server
# ------------------------------------------------------------------------------
# Main server side video server, launches on specified port for verified client.
# ------------------------------------------------------------------------------
def video_server(mode, port, auth_client_id, auth_addr, STREAM_MODE):
    """
    Starts the video server, listens for control commands and streams video frames
    to the authenticated client. This version determines the source FPS and then skips
    frames so that if, for example, the video is 20fps and the target is 1fps, it sends
    only the 1st, 21st, 41st, etc., frame.
    """
    streaming_active = False
    target_fps = 1
    quality = 10

    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    # Set socket to non-blocking to process control messages without delay.
    sock.setblocking(False)
    print(f"[+] Video server started on port {port} for {auth_client_id}")

    client_addr = auth_addr

    # Load our demo stream video
    cap = cv2.VideoCapture("artifacts/moon.mp4")
    if not cap.isOpened():
        print("[!] Error: Could not open video file 'artifacts/moon.mp4'.")
        sock.close()
        return

    if (STREAM_MODE.value == 0):
        target_fps = 1
        quality = 10
    elif (STREAM_MODE.value == 1):
        target_fps = 10
        quality = 50

    # Get the source FPS and set target FPS (e.g., 1 FPS)
    source_fps = cap.get(cv2.CAP_PROP_FPS)
    frame_id = 0

    try:
        while True:
            # Process control messages (non-blocking)
            try:
                data, recv_addr = sock.recvfrom(1024)
                if recv_addr[0] != auth_addr[0]:
                    print(f"[!] Ignoring message from wrong IP: {recv_addr}")
                else:
                    valid, plain_message = verify_message(data)
                    if valid:
                        parts = plain_message.split(":", 1)
                        if len(parts) >= 2 and parts[0] == auth_client_id:
                            client_id, command = parts
                            print(f"[+] Received command: {command}")
                            client_addr = recv_addr  # Update destination if needed.
                            if command == "START_STREAM":
                                if not streaming_active:
                                    streaming_active = True
                                    frame_id = 0  # Optionally reset frame counter.
                                ack_msg = sign_message(f"{client_id}:ACK:START_STREAM")
                                sock.sendto(ack_msg, client_addr)
                            elif command == "STOP_STREAM":
                                streaming_active = False
                                ack_msg = sign_message(f"{client_id}:ACK:STOP_STREAM")
                                sock.sendto(ack_msg, client_addr)
                            elif command == "GOODBYE":
                                streaming_active = False
                                goodbye_msg = sign_message(f"{client_id}:GOODBYE_ACK")
                                sock.sendto(goodbye_msg, client_addr)
                                break
                    else:
                        print("[!] Received invalid signature on control message.")
            except BlockingIOError:
                # No control message; that's fine.
                pass

            if streaming_active:
                # Check STREAM_MODE and set parameters inside the loop
                if STREAM_MODE.value == 0:
                    target_fps = 1
                    quality = 10
                elif STREAM_MODE.value == 1:
                    target_fps = 10
                    quality = 50
                else: # Default or fallback
                    target_fps = 1
                    quality = 10

                # Calculate frame delay and skip frames based on the potentially updated target_fps
                frame_delay = 1.0 / target_fps
                skip_frames = int(round(source_fps / target_fps)) 
                # Read the next frame from the video.
                ret, frame = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                    if not ret:
                        print("[!] Error reading frame from video file.")
                        continue

                # Encode frame to JPEG. With "low" or "high" quality
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
                result, encoded_frame = cv2.imencode('.jpg', frame, encode_param)
                if not result:
                    print("[!] Error encoding frame.")
                    continue

                frame_data = encoded_frame.tobytes()
                video_frame_send(sock, client_addr, auth_client_id, frame_id, frame_data)
                frame_id += 1

                # Skip additional frames so that we sample at the desired target rate.
                # Since cap.read() already advanced one frame, skip (skip_frames - 1) more.
                for _ in range(skip_frames - 1):
                    cap.grab()

                # Sleep to enforce timing (if necessary).
                time.sleep(frame_delay)
            else:
                # If not streaming, sleep briefly.
                time.sleep(0.01)
    except KeyboardInterrupt:
        print("[-] Video server interrupted.")
    except Exception as e:
        print(f"[!] Video server error: {e}")
    finally:
        sock.close()
        cap.release()
        print("[+] Video server closed.")
