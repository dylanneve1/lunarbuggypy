import socket

# Store found IPs from last scan
last_found_ips = []

# ------------------------------------------------------------------------------
# Function: intercom
# ------------------------------------------------------------------------------
# Listens for incoming requests from controludp to launch a scan for buggies on 
# the network.
# ------------------------------------------------------------------------------
def intercom():
    global last_found_ips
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
                last_found_ips = find_others()            #Get list of all IPs that have a buggy on them
                res = ','.join(str(ip) for ip in last_found_ips)
                sock2.sendto(res.encode(), adr)
            elif (msg == "find_coords"):
                if not last_found_ips:
                    response = "Run a scan first"
                    sock2.sendto(response.encode(), adr)
                else:
                    coords = find_coords(last_found_ips)
                    res = ','.join(str(coord.decode()) for coord in coords)
                    sock2.sendto(res.encode(), adr)
            elif msg == 'q':
                continue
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
    found_ips = []
    for i in range(2, 110):
        try:
            msg = b"anyone there?"
            add = MULTICAST_IP + str(i)
            sock.sendto(msg, (add, port))
            response, response_ip = sock.recvfrom(1024)
            print(f"[+] {response} from {response_ip}")
            found_ips.append(add)
        except TimeoutError:
            print("[-] No response on: " + add)
        except ConnectionResetError:
            print("[-] Connection Refused on: " + add)
    print(f"[+] Responses received from: {found_ips}.")
    return found_ips

# ------------------------------------------------------------------------------
# Function: find_coords
# ------------------------------------------------------------------------------
# Sends location request only to previously discovered IPs.
# ------------------------------------------------------------------------------
def find_coords(ips):
    print("[+] Asking known IPs for location")
    port = 50050
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.2)
    found_coords = []
    for add in ips:
        try:
            msg = b"wya?"
            sock.sendto(msg, (add, port))
            response, response_ip = sock.recvfrom(1024)
            print(f"[+] {response} from {response_ip}")
            found_coords.append(response)
        except TimeoutError:
            print("[-] No response on: " + add)
        except ConnectionResetError:
            print("[-] Connection Refused on: " + add)
    return found_coords

if __name__ == '__main__':
    intercom()