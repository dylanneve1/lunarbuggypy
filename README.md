# LunarBuggy
This is the git repo for Group 17's Lunar Buggy communication project.
# Dependecies
Please ensure the following python libraries are installed before running the code:
* google.genai
* pillow
* cryptography
* opencv-python
* numpy

These can be installed by running the command

`pip install -r requirements.txt`

# Run Instructions
## Running Locally
1) Please ensure that you have the required dependecies listed above.
2) Launch `main.py` in the buddyudp folder

`cd buggyudp` then `python3 main.py`.

If you want to use channel simulation, you must be using a linux machine with netem. The required commands and configuration can be seen in `buggyudp/buggyudp_settings.py`

3) Launch `main.py` in the controludp folder
`cd controludp` then `python3 main.py`

## Running on Remote Raspberry Pi
Provided the remote server is online, the controludp can be connected to the remote server. This will work with channel simulation.
1) Ensure you are in the controludp directory.

Run: `python3 main.py server` the server parameter tells the program to try and connect to the pi.

2) Provided the pi is online, the control will connect and can send commands to the buggy.

# Notes
* The interoperation commands require that a WireGuard VPN is online for them to work. Therefore it will not work when running locally and it is likely that no other buggies will be online, hence returning no results.