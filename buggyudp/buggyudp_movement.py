import socket
import random
from buggyudp_utils import send_with_ack

def movement(mode):
    if mode == "server":
        host = "0.0.0.0"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    port = 4000

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.bind((host, port))

    print("UDP Movement Server started on port", port)

    try:
        while True:
            data, addr = sock.recvfrom(1024)
            message = data.decode().strip()
            print(f"Received from {addr}: {message}")

            response = ""
            match message:
                case 'w':
                    response = "ACK:Moving"
                case 'a':
                    response = "ACK:Moving"
                case 's':
                    response = "ACK:Moving"
                case 'd':
                    response = "ACK:Moving"
                case _:
                    response = "Invalid Command"

            if response:
                sock.sendto(response.encode(), addr)
    finally:
        sock.close()
        print("Movement Server closed.")
