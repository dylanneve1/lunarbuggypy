import socket
from main import BUGGY_X_COOD
from main import BUGGY_Y_COOD

# ------------------------------------------------------------------------------
# Function: intercom
# ------------------------------------------------------------------------------
# Listens for incoming requests from controludp to launch a scan for buggies on 
# the network.
# ------------------------------------------------------------------------------
def intercom():
    host = "0.0.0.0"
    port = 45000
    sock2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock2.bind((host, port))
    print("[+] UDP Intercom Server started on port", port)
    try:
        while True:
            data, adr = sock2.recvfrom(1024)        #Listen for responses on port 60060
            msg = data.decode().strip()
            print(f"[+] Received from {adr}:{msg}")     #If we get a response, then output
            if(msg == "scan"):
                response = find_others()            #Get list of all IPs that have a buggy on them
                res = ','.join(str(re) for re in response)
                sock2.sendto(res.encode(), adr)     #Send this list back to the control on earth
            if(msg == 'q'):
                continue
            if(msg == "find_coords"):
                response = find_coords()
                res = ','.join(str(re) for re in response)
                sock2.sendto(res.encode(), adr)
    finally:
         sock2.close()

# ------------------------------------------------------------------------------
# Function: find_others
# ------------------------------------------------------------------------------
# Searches for other buggies on a given IP range across a multicast IP, returns 
# the list of discovered IPs based on which ones responded.
# ------------------------------------------------------------------------------
def find_others():
    print("[+] Searching for other buggies")
    port = 60060
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    MULTICAST_IP = "10.237.0."
    sock.settimeout(0.2)
    foundIPs = []
    for i in range (2, 110): #Sending message to each IP in DHCP range
            try:
                msg = b"anyone there?"
                add = MULTICAST_IP + str(i)
                sock.sendto(msg, (add, port))
                response, responseIP = sock.recvfrom(1024)
                print(f"[+] {response} from {responseIP}")
                foundIPs.append(add)          #If response if found then add that ip to the list
            except TimeoutError:
                print("[-] No response on: " + add)
            except ConnectionResetError:
                print("[-] Connection Refused on: " + add)
    print(f"[+] Responses received from: {foundIPs}.")
    return foundIPs

def find_coords(IP):
    print("[+] Asking known IPs for location")
    port = 50050
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.2)
    MULTICAST_IP = "10.237.0."
    found_coords = []
    for i in IP:
         try:
              msg = b"wya?"
              add = MULTICAST_IP + str(IP[i])
              sock.sendto(msg, (add, port))
              response, responseIP = sock.recvfrom(1024)
              print(f"[+] {response} from {responseIP}")
              found_coords.extend(response, responseIP)
         except TimeoutError:
              print("[-] No response on: " + add)
         except ConnectionResetError:
              print("[-] Connection Refused on: " + add)
    return found_coords

if __name__ == '__main__':
      find_others()
