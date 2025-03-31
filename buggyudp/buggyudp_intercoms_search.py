import socket

def intercom():
    host = socket.gethostname()
    port = 30000
    sock2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock2.bind((host, port))
    print("UDP Intercom Server started on port", port)
    try:
        while True:
            data, adr = sock2.recvfrom(1024)        #Listen for responses on port 60060
            msg = data.decode().strip()
            print(f"Received from {adr}:{msg}")     #If we get a response, then output
            if(msg != 'q'):
                response = find_others()            #Get list of all IPs that have a buggy on them
                res = ''.join(str(re) for re in response)
                sock2.sendto(res.encode(), adr)     #Send this list back to the control on earth
            if(msg == 'q'):
                 continue
                 
    finally:
         sock2.close()
def find_others():
    print("Searching for other buggies")
    port = 60060
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    MULTICAST_IP = "10.237.0."
    sock.settimeout(0.1)
    foundIPs = []
    for i in range (160, 254): #Sending message to each IP in DHCP range
            try:
                msg = b"anyone there?"
                add = MULTICAST_IP + str(i)
                sock.sendto(msg, (add, port))
                response, responseIP = sock.recvfrom(1024)
                print(f"{response} from {responseIP}")
                foundIPs.append(i)          #If response if found then add that ip to the list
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