import socket
import subprocess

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

def settings_server(mode):
    """UDP server to enable or disable the Moon simulation remotely."""
    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    port = 6500

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))

    print(f"UDP Settings Server started on port {port}")

    try:
        while True:
            data, addr = sock.recvfrom(1024)
            message = data.decode().strip()
            print(f"Message received from {addr}: {message}")

            response = None
            if message.lower() == 'q':
                print("Quit command received. Shutting down settings server.")
                break
            elif message == 'simulation_on':
                if mode == "server":
                    enable_moon_simulation()
                response = "ACK:SIM_ON"
            elif message == 'simulation_off':
                if mode == "server":
                    disable_moon_simulation()
                response = "ACK:SIM_OFF"

            if response:
                sock.sendto(response.encode(), addr)
    finally:
        sock.close()
        print("Settings Server closed.")
