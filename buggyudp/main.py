import threading
import sys
from buggyudp_movement import movement
from buggyudp_soil import soil_sample
from buggyudp_image import image_server  # Import the image server
from buggyudp_settings import settings_server

if __name__ == '__main__':
    mode = None

    if len(sys.argv) > 1:
        mode = sys.argv[1]

    t1 = threading.Thread(target=movement, args=(mode,))
    t2 = threading.Thread(target=soil_sample, args=(mode,))
    t3 = threading.Thread(target=image_server, args=(mode,))  # Add image server thread
    t4 = threading.Thread(target=settings_server, args=(mode,))  # Add image server thread

    t1.start()
    t2.start()
    t3.start()  # Start the image server
    t4.start()

    t1.join()
    t2.join()
    t3.join()
    t4.join()
