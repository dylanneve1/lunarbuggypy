import socket
from controludp_utils import get_input
from controludp_utils import send_with_ack

def soil_sample(mode):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    port = 5000

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    server_addr = (host, port)
    sock.settimeout(1)

    try:
        while True:
                command = get_input()
                if command.lower() == 'q':
                    break
                if (command == "soil"):
                    send_with_ack(sock, command.encode(), server_addr, "Sampling Soil")
                elif (command == "air"):
                    send_with_ack(sock, command.encode(), server_addr, "Sampling Air")
                else:
                    print("Please Enter a valid Command")
                    continue
    finally:
        sock.close()
