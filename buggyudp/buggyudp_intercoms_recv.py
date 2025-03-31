import socket
def listen():
    host = "10.237.0.22"           #Listening on WireGuard
    print("Host IP" + host)
    port = 60060
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))         #Open the UDP port for comms
    print("Listening for others on port:" + str(port))
    sock.settimeout(1)
    while(1):
        try:
            msg, adr = sock.recvfrom(1024)
            response = "Hello from: " + host #If we are pinged on that port, respond with our IP.
            response = response.encode()
            sock.sendto(response, adr)
            print("Sent Greeting")
        except TimeoutError:
            continue

if __name__ == "__main__":
    listen()
