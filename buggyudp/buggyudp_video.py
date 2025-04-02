import socket
import math
import cv2
import io
import time
from buggyudp_crypto import sign_message, verify_message

VIDEO_CHUNK_SIZE = 1024      # Size of each video data packet (excluding header)
SEPARATOR = b"||VID||"       # Separator between header and data

def video_frame_send(sock, client_addr, client_id, frame_id, frame_data):
    try:
        image_size = len(frame_data)
        total_packets = math.ceil(image_size / VIDEO_CHUNK_SIZE)
        # Minimal logging to avoid slowing things down:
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
        print(f"[!] Error in video_frame_send: {e}")
        return False

def video_server(mode, port, auth_client_id, auth_addr):
    """
    Starts the video server, listens for control commands and streams video frames
    to the authenticated client without waiting for per-packet acknowledgments.
    """
    streaming_active = False

    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    # Set the socket to non-blocking mode so we don't wait on control messages.
    sock.setblocking(False)
    print(f"[+] Video server started on port {port} for {auth_client_id}")

    client_addr = auth_addr  # Initial destination address from authentication

    cap = cv2.VideoCapture("artifacts/moon.mp4")
    if not cap.isOpened():
        print("[!] Error: Could not open video file 'artifacts/moon.mp4'.")
        sock.close()
        return

    # Remove or adjust FPS setting to match your source; here we try for 20 FPS.
    target_fps = 20
    # If the file's native FPS is lower, cap it at that.
    source_fps = cap.get(cv2.CAP_PROP_FPS)
    if source_fps > 0:
        target_fps = min(target_fps, source_fps)
    frame_delay = 1.0 / target_fps
    print(f"[+] Target FPS: {target_fps}, Frame delay: {frame_delay:.3f} sec")

    frame_id = 0

    try:
        while True:
            # Check for any control messages without blocking.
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
                            client_addr = recv_addr  # update destination if needed
                            if command == "START_STREAM":
                                if not streaming_active:
                                    streaming_active = True
                                    frame_id = 0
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
                # No control message available; that's fine.
                pass

            if streaming_active:
                ret, frame = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                    if not ret:
                        print("[!] Error reading frame from video file.")
                        continue

                # Encode frame to JPEG (using low quality for smaller size).
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 50]
                result, encoded_frame = cv2.imencode('.jpg', frame, encode_param)
                if not result:
                    print("[!] Error encoding frame.")
                    continue

                frame_data = encoded_frame.tobytes()
                video_frame_send(sock, client_addr, auth_client_id, frame_id, frame_data)
                frame_id += 1

                # Wait to match the target frame rate.
                time.sleep(frame_delay)
            else:
                # If not streaming, sleep a short time to avoid busy waiting.
                time.sleep(0.01)
    except KeyboardInterrupt:
        print("[-] Video server interrupted.")
    except Exception as e:
        print(f"[!] Video server error: {e}")
    finally:
        sock.close()
        cap.release()
        print("[+] Video server closed.")
