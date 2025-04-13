import socket
import cv2
import numpy as np
import time
from controludp_crypto import sign_message, verify_message
from controludp_utils import request_stream_control, flush_udp_socket
import platform

VIDEO_CHUNK_SIZE = 1024      # Expected video packet data size
SEPARATOR = b"||VID||"       # Must match server’s separator
WINDOW_TITLE = "Lunar Buggy Live Stream"

# ------------------------------------------------------------------------------
# Function: receive_video_frame
# ------------------------------------------------------------------------------
# Main client side video process, launches on port for verified client.
# ------------------------------------------------------------------------------
def receive_video_frame(sock, client_id, server_addr, global_timeout=2.0):
    """
    Receives UDP packets for a single frame.
    Uses a global timeout (default 2 seconds) and resets buffers when packets from a new frame arrive.
    Assumes packet header format: "frame_id:seq/total" + SEPARATOR.
    Returns (frame_id, frame_data) for the highest complete frame received during the timeout,
    or (None, None) if no complete frame is assembled.
    """
    start_time = time.time()
    highest_frame_id = -1
    frame_buffers = {}  # {frame_id: {seq: chunk}}
    frame_totals = {}   # {frame_id: total_packets}

    sock.settimeout(0.5)
    
    while time.time() - start_time < global_timeout:
        try:
            packet, addr = sock.recvfrom(VIDEO_CHUNK_SIZE + 200)
        except socket.timeout:
            continue

        if SEPARATOR not in packet:
            continue

        try:
            header, chunk = packet.split(SEPARATOR, 1)
            header_str = header.decode()
            # Expected header format: "frame_id:seq/total"
            parts = header_str.split(":")
            if len(parts) != 2:
                continue
            frame_id_str, seq_info = parts
            frame_id = int(frame_id_str)
            seq, total = map(int, seq_info.split("/"))
        except Exception as e:
            print(f"[!] Error parsing packet header: {e}")
            continue

        # If we detect a new frame (with higher ID), discard older incomplete frames.
        if frame_id > highest_frame_id:
            highest_frame_id = frame_id
            # Clear buffers for older frames.
            for fid in list(frame_buffers.keys()):
                if fid < frame_id:
                    del frame_buffers[fid]
                    del frame_totals[fid]

        # Initialize buffers if needed.
        if frame_id not in frame_buffers:
            frame_buffers[frame_id] = {}
            frame_totals[frame_id] = total

        # Add packet if not already present.
        if seq not in frame_buffers[frame_id]:
            frame_buffers[frame_id][seq] = chunk
            print(f"[+] Received packet {seq} for frame {frame_id} (Total: {total})")

        # If the frame is complete, return it immediately.
        if len(frame_buffers[frame_id]) == frame_totals[frame_id]:
            try:
                frame_data = b''.join(frame_buffers[frame_id][i] for i in range(1, total + 1))
                return frame_id, frame_data
            except Exception as e:
                print(f"[!] Error assembling frame {frame_id}: {e}")
                return None, None

    # Timeout reached without receiving a complete frame.
    return None, None

# ------------------------------------------------------------------------------
# Function: video_client
# ------------------------------------------------------------------------------
# Main client side video process, launches on port for verified client.
# ------------------------------------------------------------------------------
def video_client(mode, port, client_id):
    """
    Starts the video client:
      - Sends a START_STREAM command.
      - Then repeatedly polls for a complete frame (with a 2-second timeout per frame).
      - Displays the last good frame if no new complete frame is available.
      - Runs at a lower frame rate (e.g. 1 FPS) to cope with high latency and loss.
    """
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    is_windows = platform.system() == "Windows"

    server_addr = (host, port)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2)

    if not is_windows:
        try:
            flush_udp_socket(sock)
        except Exception as flush_err:
            print(f"Warning: Error during socket flush: {flush_err}")
            pass 

    # Create a resizable window.
    cv2.namedWindow(WINDOW_TITLE, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_TITLE, 640, 298)

    # Request stream start.
    start_cmd = sign_message(f"{client_id}:START_STREAM")
    sock.sendto(start_cmd, server_addr)
    print("[+] Video stream started. Receiving frames...")

    last_frame = None

    try:
        while True:
            frame_id, frame_data = receive_video_frame(sock, client_id, server_addr, global_timeout=2.0)
            if frame_data is not None:
                frame_array = np.frombuffer(frame_data, dtype=np.uint8)
                img = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)
                if img is not None:
                    last_frame = img
                else:
                    print(f"[!] Failed to decode frame {frame_id}.")

            if last_frame is not None:
                cv2.imshow(WINDOW_TITLE, last_frame)
            else:
                cv2.imshow(WINDOW_TITLE, np.zeros((480, 640, 3), dtype=np.uint8))

            key = cv2.waitKey(1)
            if key & 0xFF == ord('q'):
                print("[+] Quit key pressed.")
                break

    except KeyboardInterrupt:
        print("[-] Video client interrupted.")
    except Exception as e:
        print(f"[!] Video client error: {e}")
    finally:
        stop_cmd = sign_message(f"{client_id}:STOP_STREAM")
        sock.sendto(stop_cmd, server_addr)
        sock.close()
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        print("[+] Video client closed.")
