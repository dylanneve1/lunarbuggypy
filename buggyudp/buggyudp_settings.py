import socket
import subprocess
from buggyudp_crypto import sign_message, verify_message, generate_nonce

def run_command(command, require_sudo=True):
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print(f"Warning: {result.stderr}")
    except subprocess.CalledProcessError as e:
        print(f"Error running `{command}`: {e.stderr}")

def enable_moon_simulation(interface="wlan0"):
    """Enable Moon network simulation (RTT ~2600ms, ~3% packet loss, 5% corruption, 10% reordering, 2 Mbps cap with jitter and burst loss)
    **only for ports 4000, 5000, 6000**."""
    print(f"Enabling Moon Simulation on {interface} (Ports 4000, 5000, 6000)...")

    # Set up a priority queue on wlan0
    run_command(f"sudo tc qdisc add dev {interface} root handle 1: prio")

    # Create a netem rule for delay, jitter, loss, corruption, reordering, and bandwidth limits.
    # This command uses a base delay of 2400ms with 50ms jitter,
    # 3% packet loss, 5% packet corruption,
    # 10% packet reordering with a gap of 5,
    # and a rate cap of 2 Mbps.
    run_command(f"sudo tc qdisc add dev {interface} parent 1:1 handle 10: netem delay 2400ms 50ms loss 3% corrupt 5% reorder 10% gap 5 rate 2mbit")

    # Use iptables to mark **incoming** packets (PREROUTING)
    run_command("sudo iptables -t mangle -A PREROUTING -p udp --dport 4000 -j MARK --set-mark 1")
    run_command("sudo iptables -t mangle -A PREROUTING -p udp --dport 5000 -j MARK --set-mark 1")
    run_command("sudo iptables -t mangle -A PREROUTING -p udp --dport 6000 -j MARK --set-mark 1")

    # Use iptables to mark **outgoing** packets (OUTPUT) using the source port (since outgoing packets come from these ports)
    run_command("sudo iptables -t mangle -A OUTPUT -p udp --sport 4000 -j MARK --set-mark 1")
    run_command("sudo iptables -t mangle -A OUTPUT -p udp --sport 5000 -j MARK --set-mark 1")
    run_command("sudo iptables -t mangle -A OUTPUT -p udp --sport 6000 -j MARK --set-mark 1")

    # Apply the tc filter to affect only marked packets
    run_command(f"sudo tc filter add dev {interface} parent 1:0 protocol ip prio 1 handle 1 fw flowid 1:1")

def disable_moon_simulation(interface="wlan0"):
    """Disable Moon network simulation (restore normal networking)."""
    print(f"Disabling Moon Simulation on {interface}...")

    # Remove traffic control rule
    run_command(f"sudo tc qdisc del dev {interface} root")

    # Flush iptables rules (PREROUTING and OUTPUT)
    run_command("sudo iptables -t mangle -F")

def settings_server(mode, port):
    """UDP server to enable or disable the Moon simulation remotely."""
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

    print(f"UDP Settings Server started on port {port}")

    try:
        while True:
            data, addr = sock.recvfrom(1024)
            valid, plain_message = verify_message(data)
            if not valid:
                print("Received message with invalid signature, ignoring.")
                continue
            print(f"Message received from {addr}: {plain_message}")

            parts = plain_message.split(":", 1)
            if len(parts) < 2:
                print("Invalid message format, ignoring.")
                continue
            client_id, command = parts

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

            response = None
            if command.lower() == 'q':
                print("Quit command received. Shutting down settings server.")
                break
            elif command == 'simulation_on':
                if mode == "server":
                    enable_moon_simulation()
                response = "ACK:SIM_ON"
            elif command == 'simulation_off':
                if mode == "server":
                    disable_moon_simulation()
                response = "ACK:SIM_OFF"

            if response:
                ack_msg = sign_message(f"{client_id}:{response}")
                sock.sendto(ack_msg, addr)
    finally:
        sock.close()
        print("Settings Server closed.")
