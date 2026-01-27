# vidx

**vidx** (Virtual Input Device for X) is a Linux-based driver that enables intuitive control of DMX Moving Head lighting fixtures using a game controller (e.g., PS4 DualShock). It translates joystick movements into DMX control signals, converting relative joystick positions into movement speed for smooth, natural control of professional lighting equipment.

## Overview

vidx bridges the gap between gaming controllers and professional lighting control by:
- Reading input from game controllers via Linux input subsystem
- Converting joystick positions to velocity-based movement commands
- Sending real-time DMX signals to control Moving Head fixtures (Pan, Tilt, Zoom)
- Supporting additional controls like light on/off toggles

Perfect for live performances, DJ setups, or anyone wanting hands-on control of DMX lighting with intuitive joystick control.

## Prerequisites

### Hardware
- **Joystick/Game Controller**: PS4 DualShock or similar (connected via USB or Bluetooth)
- **USB DMX Controller**: Anyma uDMX or compatible USB DMX interface
- **Moving Head Light Fixture**: DMX-compatible moving head fixture

### Software
- **Operating System**: Linux (requires evdev input subsystem)
- **Python**: Python 3.x
- **Python Libraries**:
  - `evdev` - Linux input device event handling
  - `pyudmx` - USB DMX controller interface

## Installation

1. Install system dependencies:
```bash
sudo apt-get install python3 python3-pip
```

2. Install Python dependencies:
```bash
pip3 install evdev pyudmx
```

3. Clone the repository:
```bash
git clone https://github.com/seppgraf/vidx.git
cd vidx
```

## Usage

### 1. Connect Your Hardware
- Connect your joystick via USB or Bluetooth
- Connect the USB DMX controller to your computer
- Connect the DMX controller to your Moving Head fixture
- Configure your fixture to DMX address 1 (or adjust the code accordingly)

### 2. Configure Input Device
Find your input device:
```bash
ls /dev/input/event*
```

If your joystick is not on `/dev/input/event4`, edit `main.py` and update the `device_path` variable:
```python
device_path = '/dev/input/eventX'  # Replace X with your device number
```

Set appropriate permissions:
```bash
sudo chmod +r /dev/input/event4  # Or your device path
```

### 3. Run vidx
```bash
python3 main.py
```

### 4. Control Your Lighting
- **Left Stick**: Controls Pan (horizontal) and Tilt (vertical) movement
  - Move stick from center to control movement speed
  - Further from center = faster movement
  - Dead zone near center prevents drift
- **Right Stick**: Controls Zoom
- **L1 Button (BTN_TL)**: Toggle light on/off

## Integration with QLC+

vidx sends DMX signals directly to the hardware controller. It can run alongside QLC+ for additional control or monitoring capabilities. Configure QLC+ to work with your DMX setup as needed.

## Documentation

For a comprehensive overview of the system architecture, design patterns, technical details, and DMX channel mappings, see [ARCHITECTURE.md](ARCHITECTURE.md).

## License

See [LICENSE](LICENSE) file for details.
