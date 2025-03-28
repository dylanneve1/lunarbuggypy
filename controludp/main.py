import sys
from controludp_movement import movement
from controludp_soil import soil_client
from controludp_image import image_client
from controludp_settings import settings_client

MOVEMENT_PORT = 4000
SAMPLE_PORT = 5000
IMAGE_PORT = 6000
SETTINGS_PORT = 6500

if __name__ == '__main__':
    mode = None

    while True:
        print("Please Choose a function")
        print("1: movement")
        print("2: soil sampling")
        print("3: Get Image")
        print("4: Enter Settings")
        print("exit: Exit the program")
        
        if len(sys.argv) > 1:
            mode = sys.argv[1]

        choice = input("-> ")
        match choice:
            case '1':
                movement(mode, MOVEMENT_PORT)
            case '2':
                soil_client(mode, SAMPLE_PORT)
            case '3':
                image_client(mode, IMAGE_PORT)
            case '4':
                settings_client(mode, SETTINGS_PORT)
            case 'exit':
                print("Program Terminating")
                break
            case _:
                print("Invalid Input Command")
