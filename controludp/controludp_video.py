import socket
import cv2
import numpy as np
import time
from controludp_crypto import sign_message, verify_message
from controludp_utils import request_stream_control  # if available; otherwise use control messages

VIDEO_CHUNK_SIZE = 1024      # Expected video packet data size
SEPARATOR = b"||VID||"       # Must match server’s separator
WINDOW_TITLE = "Lunar Buggy Live Stream"

def receive_video_frame(sock, client_id, server_addr):
    """
    Listens for UDP packets and reassembles a video frame.
    Assumes packet header format "frame_id:seq/total" + SEPARATOR.
    Returns (frame_id, frame_data) when a complete frame is assembled.
    """
    frame_buffers = {}     # {frame_id: {seq: chunk, ...}}
    frame_totals = {}      # {frame_id: total_packets}
    frame_timestamps = {}  # {frame_id: first packet arrival time}

    sock.settimeout(0.5)
    while True:
        try:
            packet, addr = sock.recvfrom(VIDEO_CHUNK_SIZE + 200)
        except socket.timeout:
            # Timeout: check for frames that are too old and discard them.
            now = time.time()
            for fid in list(frame_timestamps.keys()):
                if now - frame_timestamps[fid] > 1.0:
                    print(f"[!] Timeout assembling frame {fid}. Discarding incomplete data.")
                    del frame_buffers[fid]
                    del frame_totals[fid]
                    del frame_timestamps[fid]
            continue

        if SEPARATOR not in packet:
            continue

        try:
            header, chunk = packet.split(SEPARATOR, 1)
            header_str = header.decode()
            # Expect header format: "frame_id:seq/total"
            parts = header_str.split(":")
            if len(parts) != 2:
                continue
            frame_id_str, seq_info = parts
            frame_id = int(frame_id_str)
            seq, total = map(int, seq_info.split("/"))
        except Exception as e:
            print(f"[!] Error parsing packet header: {e}")
            continue

        # Initialize buffers for a new frame.
        if frame_id not in frame_buffers:
            frame_buffers[frame_id] = {}
            frame_totals[frame_id] = total
            frame_timestamps[frame_id] = time.time()

        # Only add the packet if not already received.
        if seq not in frame_buffers[frame_id]:
            frame_buffers[frame_id][seq] = chunk
            print(f"[+] Received packet {seq} for frame {frame_id} (Total: {total})")

        # If we have all packets for the frame, assemble and return.
        if len(frame_buffers[frame_id]) == frame_totals[frame_id]:
            frame_data = b''.join(frame_buffers[frame_id][i] for i in range(1, total + 1))
            del frame_buffers[frame_id]
            del frame_totals[frame_id]
            del frame_timestamps[frame_id]
            return frame_id, frame_data

def video_client(mode, port, client_id):
    """
    Starts the video client.
    Sends a START_STREAM command and then continuously receives and displays frames.
    """
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()
    server_addr = (host, port)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2)

    # Create a resizable window.
    cv2.namedWindow(WINDOW_TITLE, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_TITLE, 640, 480)

    # Request the stream start.
    start_cmd = sign_message(f"{client_id}:START_STREAM")
    sock.sendto(start_cmd, server_addr)
    print("[+] Video stream started. Receiving frames...")

    try:
        while True:
            frame_id, frame_data = receive_video_frame(sock, client_id, server_addr)
            if frame_data is None:
                print(f"[!] Frame {frame_id} incomplete, skipping.")
                continue

            frame_array = np.frombuffer(frame_data, dtype=np.uint8)
            img = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)
            if img is not None:
                cv2.imshow(WINDOW_TITLE, img)
            else:
                print(f"[!] Failed to decode frame {frame_id}.")

            # Process window events and check for quit key.
            key = cv2.waitKey(1)
            if key & 0xFF == ord('q'):
                print("[+] Quit key pressed.")
                break

    except KeyboardInterrupt:
        print("[-] Video client interrupted.")
    except Exception as e:
        print(f"[!] Video client error: {e}")
    finally:
        # Send a stop command to the server.
        stop_cmd = sign_message(f"{client_id}:STOP_STREAM")
        sock.sendto(stop_cmd, server_addr)
        sock.close()
        cv2.destroyAllWindows()
        # A short wait to ensure all GUI events are processed.
        cv2.waitKey(1)
        print("[+] Video client closed.")
