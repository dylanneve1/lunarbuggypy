import socket
from PIL import Image
import time
import io
from buggyudp_crypto import sign_message, verify_message

# ------------------------------------------------------------------------------
# Function: send_with_ack
# ------------------------------------------------------------------------------
# Takes in a socket, host address, port and expected acknowledgement, uses defa-
# ult timeout of 3s and max retries of 3.
# ------------------------------------------------------------------------------
def send_with_ack(sock, packet, addr, expected_ack, max_retries=3, timeout=3):
    original_timeout = sock.gettimeout()
    sock.settimeout(timeout)
    for attempt in range(max_retries):
        try:
            # Send the packet directly (it is already signed by the caller)
            sock.sendto(packet, addr)
            ack, _ = sock.recvfrom(1024)
            valid, plain_ack = verify_message(ack)
            if not valid:
                print(f"Invalid ACK signature: {ack_str}")
                continue
            if plain_ack == expected_ack:
                print(f"Received expected ACK: {plain_ack}")
                sock.settimeout(original_timeout)
                return True
            else:
                print(f"Received unexpected ACK: {plain_ack} (Expected: {expected_ack}), attempt {attempt+1}/{max_retries}")
        except socket.timeout:
            print(f"Timeout waiting for {expected_ack}, attempt {attempt+1}/{max_retries}")
        except Exception as e:
            print(f"Error in send_with_ack: {e}")
    sock.settimeout(original_timeout)
    return False

# ------------------------------------------------------------------------------
# Function: convert_png_to_jpeg
# ------------------------------------------------------------------------------
# Takes in an image and quality, using 75% as default, re-encodes the image to
# jpeg format using the specified quality and returns the data in bytes.
# ------------------------------------------------------------------------------
def convert_png_to_jpeg(image_path, quality=75):
    """
    Convert a PNG image to JPEG with the given quality.
    Returns the JPEG image data as bytes.
    """
    with Image.open(image_path) as img:
        # Ensure image is in RGB mode (JPEG doesn't support alpha channel)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        output = io.BytesIO()
        img.save(output, format="JPEG", quality=quality)
        jpeg_data = output.getvalue()
        output.close()
        return jpeg_data

# ------------------------------------------------------------------------------
# Function: send_window
# ------------------------------------------------------------------------------
# Takes in sock, address, packets, window_size and some statistic variables and 
# sends batches of packets, waiting for acknowledgements and adding missing pac-
# kets to the next window.
# ------------------------------------------------------------------------------
def send_window(sock, addr, packets, window_size, retransmissions, client_id, average_rtt, max_retries=10, ack_timeout=3):
    """
    Sends packets using a sliding window protocol. ACKs may arrive out-of-order.
    Only unacknowledged packets in the current window are resent.
    Returns True if all packets are acknowledged; otherwise, returns False.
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

                valid, plain_ack = verify_message(ack)
                if not valid:
                    print(f"Invalid ACK signature: {ack}")
                    continue

                if plain_ack.startswith("ACK:"):
                    parts = plain_ack.split(":")
                    if len(parts) == 3 and parts[2] == client_id:
                        try:
                            seq_ack = int(parts[1])
                        except ValueError:
                            continue
                        if seq_ack in packets and seq_ack not in acked:
                            acked.add(seq_ack)
                            if seq_ack in send_times:
                                rtt = (time.time() - send_times[seq_ack]) * 1000
                                average_rtt[0] += rtt
                                estimated_rtt = rtt
                                print(f"Received ACK for packet {seq_ack} from {client_id}, RTT: {rtt:.2f}ms")
                    else:
                        print(f"Received unknown ACK: {plain_ack}")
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

# ------------------------------------------------------------------------------
# Function: adjust_window_size
# ------------------------------------------------------------------------------
# Takes in current window size, RTT and loss_rate and decides how to adjust.
# ------------------------------------------------------------------------------
def adjust_window_size(current_window, rtt, loss_rate):
    """Dynamically adjust the window size based on RTT and packet loss."""
    if loss_rate > 5:  # If packet loss exceeds 5%, decrease window
        return max(5, current_window - 5)
    elif rtt < 50:  # Fast network, increase aggressively
        return min(100, current_window + 10)
    elif rtt < 100:  # Medium latency, increase moderately
        return min(50, current_window + 5)
    else:  # High latency, be cautious
        return min(30, current_window + 2)
