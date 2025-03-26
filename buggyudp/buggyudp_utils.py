import socket
from PIL import Image
import io

def send_with_ack(sock, packet, addr, expected_ack, max_retries=3, timeout=3):
    original_timeout = sock.gettimeout()
    sock.settimeout(timeout)
    for attempt in range(max_retries):
        try:
            sock.sendto(packet, addr)
            ack, _ = sock.recvfrom(1024)
            if ack.decode().strip() == expected_ack:
                print(f"Received expected ACK: {expected_ack}")
                sock.settimeout(original_timeout)
                return True
            else:
                print(f"Received unexpected ACK: {ack.decode().strip()} (Expected: {expected_ack}), attempt {attempt+1}/{max_retries}")
        except socket.timeout:
            print(f"Timeout waiting for {expected_ack}, attempt {attempt+1}/{max_retries}")
        except Exception as e:
            print(f"Error in send_with_ack: {e}")
    sock.settimeout(original_timeout)
    return False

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
