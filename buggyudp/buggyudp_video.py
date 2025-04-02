import socket
import math
import cv2
import io
from buggyudp_crypto import sign_message, verify_message

VIDEO_CHUNK_SIZE = 1024      # Size of each video data packet (excluding header)
SEPARATOR = b"||VID||"       # Separator between header and data

def video_frame_send(sock, client_addr, client_id, frame_id, frame_data):
    try:
        image_size = len(frame_data)
        total_packets = math.ceil(image_size / VIDEO_CHUNK_SIZE)
        print(f"[+] Sending frame {frame_id} with {total_packets} packets to {client_id}")

        for seq in range(1, total_packets + 1):
            chunk_start = (seq - 1) * VIDEO_CHUNK_SIZE
            chunk_end = chunk_start + VIDEO_CHUNK_SIZE
            chunk = frame_data[chunk_start:chunk_end]
            header = f"{frame_id}:{seq}/{total_packets}".encode() + SEPARATOR
            packet = header + chunk

            # Reduced redundancy: send twice instead of three times
            for _ in range(3):
                sock.sendto(packet, client_addr)
        print(f"[+] Frame {frame_id} sent.")
        return True
    except Exception as e:
        print(f"[!] Error in video_frame_send for {client_id}: {e}")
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
    sock.settimeout(0.5)  # Use a short timeout for control message polling
    print(f"[+] Video server started on port {port} for {auth_client_id}")

    client_addr = auth_addr  # Initial destination address from authentication

    cap = cv2.VideoCapture("artifacts/moon.mp4")
    if not cap.isOpened():
        print("[!] Error: Could not open video file 'artifacts/moon.mp4'.")
        sock.close()
        return

    # Set a low FPS for testing; adjust as needed.
    fps = 0.5
    cap.set(cv2.CAP_PROP_FPS, fps)
    frame_id = 0

    try:
        while True:
            # Poll for control commands (START_STREAM, STOP_STREAM, GOODBYE)
            try:
                data, recv_addr = sock.recvfrom(1024)
                if recv_addr[0] != auth_addr[0]:
                    print(f"[!] Received message from wrong IP {recv_addr}, expected {auth_addr}.")
                    continue
                valid, plain_message = verify_message(data)
                if not valid:
                    print("[!] Received control message with invalid signature.")
                    continue
                parts = plain_message.split(":", 1)
                if len(parts) < 2 or parts[0] != auth_client_id:
                    print(f"[!] Invalid or unauthorized message: {plain_message}")
                    continue

                client_id, command = parts
                print(f"[+] Received command: {command} from {client_id}")
                client_addr = recv_addr  # Update destination address

                if command == "START_STREAM":
                    if not streaming_active:
                        print(f"[+] Starting video stream for {client_id}")
                        streaming_active = True
                        frame_id = 0
                    ack_msg = sign_message(f"{client_id}:ACK:START_STREAM")
                    sock.sendto(ack_msg, client_addr)
                elif command == "STOP_STREAM":
                    if streaming_active:
                        print(f"[+] Stopping video stream for {client_id}")
                        streaming_active = False
                    ack_msg = sign_message(f"{client_id}:ACK:STOP_STREAM")
                    sock.sendto(ack_msg, client_addr)
                elif command == "GOODBYE":
                    print(f"[+] Received GOODBYE from {client_id}. Shutting down video server.")
                    streaming_active = False
                    goodbye_msg = sign_message(f"{client_id}:GOODBYE_ACK")
                    sock.sendto(goodbye_msg, client_addr)
                    break
            except socket.timeout:
                # No control message received; continue to streaming if active.
                pass
            except Exception as e:
                print(f"[!] Error receiving control command: {e}")

            if streaming_active:
                ret, frame = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                    if not ret:
                        print("[!] Error reading frame from video file.")
                        continue

                # Encode frame to JPEG (low quality to reduce size)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 10]
                result, encoded_frame = cv2.imencode('.jpg', frame, encode_param)
                if not result:
                    print("[!] Error encoding frame.")
                    continue

                frame_data = encoded_frame.tobytes()
                video_frame_send(sock, client_addr, auth_client_id, frame_id, frame_data)
                frame_id += 1
    except KeyboardInterrupt:
        print("[-] Video server interrupted.")
    except Exception as e:
        print(f"[!] Video server error: {e}")
    finally:
        sock.close()
        cap.release()
        print(f"[+] Video server on port {port} closed.")
