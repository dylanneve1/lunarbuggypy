import socket
def find_others():
    host = socket.gethostname()
    port = 6000
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    MULTICAST_IP = "192.168.1."
    sock.settimeout(0.3)

    for i in range (0, 255): #Sending message to each IP in DHCP range
            try:
                msg = b"anyone there?"
                add = MULTICAST_IP + str(i)
                sock.sendto(msg, (add, port))
                response, responseIP = sock.recvfrom(1024)
                print(f"{response} from {responseIP}")
            except TimeoutError:
                print("No response on: " + add)

if __name__ == '__main__':
      find_others()