import socket

def intercom():
    host = socket.gethostname()
    port = 30000
    sock2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock2.bind((host, port))
    print("UDP Intercom Server started on port", port)
    try:
        while True:
            data, adr = sock2.recvfrom(1024)
            msg = data.decode().strip()
            print(f"Received from {adr}:{msg}")
            if(msg):
                response = find_others()
                res = ''.join(str(re) for re in response)
                sock2.sendto(res.encode(), adr)
    finally:
         sock2.close()
def find_others():
    host = "10.237.0.222"
    print("Searching for other buggies")
    port = 60060
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    MULTICAST_IP = "10.237.0."
    sock.settimeout(3)
    foundIPs = []

    for i in range (160, 254): #Sending message to each IP in DHCP range
            try:
                msg = b"anyone there?"
                add = MULTICAST_IP + str(i)
                sock.sendto(msg, (add, port))
                response, responseIP = sock.recvfrom(1024)
                print(f"{response} from {responseIP}")
                foundIPs.append(i)
            except TimeoutError:
                print("No response on: " + add)
            except ConnectionResetError:
                print("Connection Refused on: " + add)
            finally:
                print("IPs found on: ")
                print(foundIPs)
    return foundIPs

if __name__ == '__main__':
      find_others()