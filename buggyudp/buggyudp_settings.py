import socket
import subprocess
from buggyudp_crypto import sign_message, verify_message, generate_nonce

# ------------------------------------------------------------------------------
# Function: run_command
# ------------------------------------------------------------------------------
# Used for running shell commands, requires sudo permissions.
# ------------------------------------------------------------------------------
def run_command(command, require_sudo=True):
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print(f"Warning: {result.stderr}")
    except subprocess.CalledProcessError as e:
        print(f"Error running `{command}`: {e.stderr}")

# ------------------------------------------------------------------------------
# Function: enable_moon_simulation
# ------------------------------------------------------------------------------
# Takes in a interface, using wlan0 as default. Enable our custom traffic contr-
# ol and IP Table rules. Simulating a 2mbit connection, as well as delay, packet
# loss, packet re-ordering, jitter, loss and more.
# ------------------------------------------------------------------------------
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
    run_command("sudo iptables -t mangle -A PREROUTING -p udp --dport 40000:50000 -j MARK --set-mark 1")

    # Use iptables to mark **outgoing** packets (OUTPUT) using the source port (since outgoing packets come from these ports)
    run_command("sudo iptables -t mangle -A OUTPUT -p udp --sport 40000:50000 -j MARK --set-mark 1")

    # Apply the tc filter to affect only marked packets
    run_command(f"sudo tc filter add dev {interface} parent 1:0 protocol ip prio 1 handle 1 fw flowid 1:1")

# ------------------------------------------------------------------------------
# Function: disable_moon_simulation
# ------------------------------------------------------------------------------
# Takes in a interface, using wlan0 as default. Disables any custom traffic con-
# trol and IP Table rules.
# ------------------------------------------------------------------------------
def disable_moon_simulation(interface="wlan0"):
    """Disable Moon network simulation (restore normal networking)."""
    print(f"Disabling Moon Simulation on {interface}...")

    # Remove traffic control rule
    run_command(f"sudo tc qdisc del dev {interface} root")

    # Flush iptables rules (PREROUTING and OUTPUT)
    run_command("sudo iptables -t mangle -F")

# ------------------------------------------------------------------------------
# Function: settings_server
# ------------------------------------------------------------------------------
# Takes in a host address (mode), port and authenticated address and client. Li-
# stens for messages, only accepting from the authenticated client and address.
# Waits for simulation commands or GOODBYE command.
# ------------------------------------------------------------------------------
def settings_server(mode, port, auth_client_id, auth_addr, STREAM_MODE):
    """UDP server to enable or disable the Moon simulation remotely."""
    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))

    try:
        while True:
            try:
                data, addr = sock.recvfrom(1024)
            except Exception as e:
                print(f"Error receiving command: {e}")
                continue

            if addr[0] != auth_addr[0]:
                print(f"Received message from wrong IP {addr}, expected {auth_addr}. Possible spoofing attempt.")
                continue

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

            if client_id != auth_client_id:
                print(f"ClientID not authenticated, ignoring message from {addr}.")
                sock.sendto(sign_message(f"{client_id}:NO_AUTH"), addr)
                continue

            if command == "GOODBYE":
                sock.sendto(sign_message(f"{client_id}:GOODBYE_ACK"), addr)
                print(f"Client {client_id} said goodbye and disconnected on port {port}")
                break

            response = None
            if command == 'simulation_on':
                if mode == "server":
                    enable_moon_simulation()
                response = "ACK:SIM_ON"
                STREAM_MODE.value = 0
            elif command == 'simulation_off':
                if mode == "server":
                    disable_moon_simulation()
                response = "ACK:SIM_OFF"
                STREAM_MODE.value = 1

            if response:
                ack_msg = sign_message(f"{client_id}:{response}")
                sock.sendto(ack_msg, addr)
    finally:
        sock.close()
        print("Settings Server closed.")
