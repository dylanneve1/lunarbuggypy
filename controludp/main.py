import sys
from controludp_crypto import perform_handshake_and_get_ports
from controludp_movement import movement
from controludp_soil import soil_client
from controludp_intercom import intercom
from controludp_soil import soil_client
from controludp_image import image_client
from controludp_settings import settings_client
from controludp_utils import send_goodbye_to_all

# Port used for authentication
AUTH_PORT = 6000

if __name__ == '__main__':
    mode = None
    if len(sys.argv) > 1:
        mode = sys.argv[1]

    # Authenticate once at start and fetch ports
    client_id, port_map = perform_handshake_and_get_ports(mode, AUTH_PORT)
    if not port_map:
        print("[-] Failed to get service ports from server.")
        sys.exit(1)

    while True:
        print("Please Choose a function")
        print("1: movement")
        print("2: soil sampling")
        print("3: Get Image")
        print("4: Enter Settings")
        print("5: intercoms")
        print("exit: Exit the program")

        choice = input("-> ").strip()
        match choice:
            case '1':
                movement(mode, port_map['MOVEMENT'], client_id)
            case '2':
                soil_client(mode, port_map['SOIL'], client_id)
            case '3':
                image_client(mode, port_map['IMAGE'], client_id)
            case '4':
                settings_client(mode, port_map['SETTINGS'], client_id)
            case '5':
                intercom(mode)

            case 'exit':
                print("Program Terminating")
                send_goodbye_to_all(mode, client_id, port_map)
                break
            case _:
                print("Invalid Input Command")
