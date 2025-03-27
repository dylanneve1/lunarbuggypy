import socket
from controludp_utils import get_input
from controludp_utils import send_with_ack

def settings_client(mode):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    port = 6500

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    server_addr = (host, port)
    sock.settimeout(1)

    try:
        while True:
                command = input("Enter 'simulation_on' or 'simulation_off' to enable or disable port simulation, or 'q' to quit: ")
                if command.lower() == 'q':
                    break
                if (command == "simulation_on"):
                    send_with_ack(sock, command.encode(), server_addr, "ACK:SIM_ON")
                elif (command == "simulation_off"):
                    send_with_ack(sock, command.encode(), server_addr, "ACK:SIM_OFF")
                else:
                    print("Please Enter a valid Command")
                    continue
    finally:
        sock.close()
