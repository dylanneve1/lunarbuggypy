import threading
import sys
from buggyudp_movement import movement
from buggyudp_soil import soil_sample
from buggyudp_image import image_server  # Import the image server
from buggyudp_settings import settings_server

MOVEMENT_PORT = 4000
SAMPLE_PORT = 5000
IMAGE_PORT = 6000
SETTINGS_PORT = 6500

if __name__ == '__main__':
    mode = None

    if len(sys.argv) > 1:
        mode = sys.argv[1]

    t1 = threading.Thread(target=movement, args=(mode, MOVEMENT_PORT))
    t2 = threading.Thread(target=soil_sample, args=(mode, SAMPLE_PORT))
    t3 = threading.Thread(target=image_server, args=(mode, IMAGE_PORT))
    t4 = threading.Thread(target=settings_server, args=(mode, SETTINGS_PORT))

    t1.start()
    t2.start()
    t3.start()
    t4.start()

    t1.join()
    t2.join()
    t3.join()
    t4.join()
