import sys
from controludp_movement import movement
from controludp_soil import soil_sample
from controludp_image import image_client
from controludp_settings import settings_client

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
                movement(mode)
            case '2':
                soil_sample(mode)
            case '3':
                image_client(mode)
            case '4':
                settings_client(mode)
            case 'exit':
                print("Program Terminating")
                break
            case _:
                print("Invalid Input Command")
