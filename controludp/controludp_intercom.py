import socket
from controludp_utils import get_input

def intercom():
    host = socket.gethostname()
    port = 30000

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_addr = (host, port)
    sock.settimeout(100)

    try:
        while True:
            try:
                command = get_input()
                if command.lower() == 'q':
                    break
                sock.sendto(command.encode(), server_addr)
                
                
                
                data, addr = sock.recvfrom(1024)
                print("Response:", data.decode())

            except socket.timeout:
                print("Request Timed Out")
                continue
    finally:
        sock.close()
