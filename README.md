# vidx

**vidx** (Virtual Input Device for X) is a Python-based Linux driver that enables intuitive control of DMX Moving Head lighting fixtures using a game controller (e.g., PS4 DualShock). It translates joystick movements into DMX control signals, converting relative joystick positions into movement speed for smooth, natural control of professional lighting equipment.

## Overview

vidx bridges the gap between gaming controllers and professional lighting control by:
- Reading input from game controllers via Linux input subsystem
- Converting joystick positions to velocity-based movement commands
- Sending real-time DMX signals to control Moving Head fixtures (Pan, Tilt, Zoom)
- Supporting additional controls like light on/off toggles

## Prerequisites

### Hardware
- **Joystick/Game Controller**: PS4 DualShock or similar (connected via USB or Bluetooth)
- **USB DMX Controller**: Anyma uDMX or compatible USB DMX interface
- **Moving Head Light Fixture**: U'King ZQ02356, or a model with a fixture profile in `dmx.py`

### Software
- **Operating System**: Linux (requires evdev input subsystem)
- **Python**: Python 3.11 or newer
- **Python Libraries**:
  - `evdev` - Linux input device event handling
  - `udmx-pyusb` - USB DMX controller interface (provides the module `pyudmx`)

## Installation

1. Install system dependencies:
```bash
sudo apt-get install python3 python3-pip
```

2. Clone the repository:
```bash
git clone https://github.com/seppgraf/vidx.git
cd vidx
```

3. Install the Python dependencies:
```bash
python3 -m venv .venv
. .venv/bin/activate
pip install evdev udmx-pyusb
```

For development, install [uv](https://docs.astral.sh/uv/) and run `uv sync`. It installs the locked versions and the test tools.

## Usage

### 1. Connect Your Hardware
- Connect your joystick via USB or Bluetooth
- Connect the USB DMX controller to your computer
- Connect the DMX controller to your Moving Head fixture
- Configure the U'King ZQ02356 to use the [documented channel layout](ARCHITECTURE.md#4-dmx-output-and-channel-mapping) and DMX start address 1 by default.

### 2. Configure Input Device
Find your input device:
```bash
ls /dev/input/event*
```

If your joystick is not on `/dev/input/event4`, edit `inputs/evdev_source.py` and change the default of `device_path`:
```python
def __init__(self, device_path="/dev/input/eventX"):  # Replace X with your device number
```

Set appropriate permissions:
```bash
sudo chmod +r /dev/input/event4  # Or your device path
```

### 3. Run vidx
```bash
python3 main.py
```

To select a fixture profile and a different start address, configure the same address on the fixture:

```bash
python3 main.py --fixture uking-zq02356 --dmx-address 20
```

Only one fixture is controlled at a time. `uking-zq02356` is the only built-in profile; see [the fixture extension points](ARCHITECTURE.md#9-extension-points) to add another model.

### 4. Control Your Lighting
- **Left Stick**: Controls Pan (horizontal) and Tilt (vertical) movement
  - Move stick from center to control movement speed
  - Further from center = faster movement
  - Dead zone near center prevents drift
- **Right Stick**: Controls Zoom
- **L1 Button (BTN_TL)**: Toggle light on/off

## Running as a systemd service

`vidx.service` starts vidx through `start.sh`. Both expect the repository in `/home/rpidmx/GIT/vidx`, and `start.sh` expects the virtual environment in `/home/rpidmx/python_venv/venv_vidx`. Change the paths in both files if yours differ. The service runs as root.

Install the service once, from the repository directory:
```bash
sudo cp vidx.service /etc/systemd/system/
sudo systemctl daemon-reload
```

Stop, start and restart vidx:
```bash
sudo systemctl stop vidx
sudo systemctl start vidx
sudo systemctl restart vidx
```

- **Stop**: stopping does not switch the light off, so it can stay on. Switch it off with L1 before you stop or restart vidx.
- **Start and restart**: the lamp moves to its start position with the light off. Make sure it can move freely.
- **After a controller loss**: reconnect the controller, then restart vidx.

Start vidx automatically at boot, or turn that off again:
```bash
sudo systemctl enable vidx
sudo systemctl disable vidx
```

`enable` and `disable` do not start or stop vidx now.

Check the service:
```bash
systemctl status vidx
```

`active (running)` does not guarantee that DMX output works. If the lamp does not react, check the controller and the DMX adapter, then restart vidx.

## Integration with QLC+

Do not let vidx and QLC+ use the same DMX adapter. vidx writes all 512 channels about ten times a second and sets every channel outside its own fixture to 0, which switches off other fixtures on that adapter.

## Documentation

- [specs/](specs/README.md): what VIDX does, as numbered requirements, and its known weaknesses
- [ARCHITECTURE.md](ARCHITECTURE.md): processes, hardware, channel mapping and deployment
- [docs/DESIGN.md](docs/DESIGN.md): modules and interfaces
- [docs/factory.md](docs/factory.md): how changes are made
- [Dashboard](https://seppgraf.github.io/vidx/): test results, requirement coverage and open points

## License

See [LICENSE](LICENSE) file for details.
