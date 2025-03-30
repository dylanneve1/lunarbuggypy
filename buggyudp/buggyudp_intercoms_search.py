import socket
def find_others():
    host = "10.237.0.222"
    port = 60060
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    MULTICAST_IP = "10.237.0."
    sock.settimeout(0.2)

    for i in range (210, 255): #Sending message to each IP in DHCP range
            try:
                msg = b"anyone there?"
                add = MULTICAST_IP + str(i)
                sock.sendto(msg, (add, port))
                response, responseIP = sock.recvfrom(1024)
                print(f"{response} from {responseIP}")
            except TimeoutError:
                print("No response on: " + add)
            except ConnectionResetError:
                print("Connection Refused on: " + add)

if __name__ == '__main__':
      find_others()