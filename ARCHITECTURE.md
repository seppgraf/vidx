# Software Architecture Overview - VIDX

## 1. System Overview

VIDX (Virtual Input Device for X) is a Linux-based virtual input device driver designed to control Moving Head lighting fixtures through a joystick interface. The system acts as a middleware layer that translates joystick inputs into DMX (Digital Multiplex) control signals for professional lighting control, enabling intuitive manual control of moving head fixtures that can be integrated with lighting control software like QLC+.

### Purpose
- Enable intuitive control of Moving Head lighting fixtures (Pan/Tilt) using game controllers (e.g., PS4 DualShock)
- Convert relative joystick positions into movement speed for smoother, more natural control
- Provide real-time lighting control through DMX protocol

### Key Features
- Real-time joystick input processing
- Multi-process architecture for concurrent input handling and DMX output
- Speed-based movement control (joystick position determines movement speed, not absolute position)
- Support for additional controls (zoom, light on/off toggles)
- High-resolution internal position tracking (16-bit precision)

## 2. Architecture Pattern

VIDX follows a **Multi-Process Architecture** pattern, specifically implementing a **Producer-Consumer** model with shared memory for inter-process communication.

### Architecture Characteristics
- **Concurrent Processing**: Separate processes for input capture and DMX output
- **Shared Memory**: Inter-process communication via multiprocessing arrays
- **Event-Driven**: Input process responds to hardware events
- **Control Loop**: DMX process runs a continuous control loop

## 3. System Components

### 3.1 Core Components

#### Input Process (`input_process`)
**Responsibility**: Capture and process joystick input events

**Key Functions**:
- Reads events from Linux input device (`/dev/input/event4`)
- Monitors absolute axis movements (event codes 0, 1, 4, 5)
- Monitors button presses (BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST, BTN_TL, BTN_TR)
- Writes normalized values to shared memory array

**Input Mappings**:
- Event code 1 (labeled ABS_Y in code) → Array index 0 → Tilt control
- Event code 0 (labeled ABS_Z in code) → Array index 1 → Pan control  
- Event code 4 (labeled ABS_RY in code) → Array index 2 → Zoom control
- Event code 5 (labeled ABS_RZ in code) → Array index 3 → Reserved/unused
- Buttons (indices 4-9): Various control functions including light on/off toggle

**Note**: The event code labels in the source code may not match standard evdev naming conventions. Event codes 0 and 1 are typically ABS_X and ABS_Y respectively.

#### DMX Process (`dmx_process`)
**Responsibility**: Generate and transmit DMX control signals

**Key Functions**:
- Reads joystick values from shared memory
- Calculates movement speed based on joystick position
- Maintains current position state for pan/tilt
- Sends DMX commands to lighting fixture
- Handles additional features (zoom, light toggle)

**Control Algorithm**:
- Dead zone: ±10 units from center (127) to prevent drift
- Speed calculation: `speed = (position - threshold) * 0.05` for pan/tilt
- Speed calculation: `speed = (position - threshold) * 0.2` for zoom
- Position bounds: 0-255 (8-bit DMX standard)
- Update rate: 200ms (5 Hz)

#### High-Resolution Position Tracker (`high_res` class)
**Responsibility**: Maintain internal position state with higher precision than DMX

**Features**:
- 16-bit position tracking (0x0000 to 0xFFFF)
- Safe increment/decrement with bounds checking
- Conversion methods to extract high/low bytes for DMX transmission

**Implementation Status**: The class is defined and instantiated in the DMX process (lines 108-112), but contains a bug: the code attempts to call a non-existent `set_high()` method. The class only provides `get_high()` and `get_low()` methods but no setter methods. This would cause a runtime error. As a result, the high-resolution tracking is not currently functional in the implementation.

### 3.2 Data Flow

```
┌─────────────────┐
│  Joystick       │
│  Hardware       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Linux Input    │
│  Subsystem      │
│ /dev/input/     │
│  event4         │
└────────┬────────┘
         │ (evdev events)
         ▼
┌─────────────────┐
│  Input Process  │
│  - Read events  │
│  - Normalize    │
│  - Filter       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Shared Memory   │
│  Array (10 int) │
│  - Axes [0-3]   │
│  - Buttons[4-9] │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  DMX Process    │
│  - Read state   │
│  - Calculate    │
│  - Control loop │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  pyudmx Driver  │
│  (USB DMX)      │
└────────┬────────┘
         │ (USB)
         ▼
┌─────────────────┐
│  DMX Controller │
│  Hardware       │
│  (Anyma uDMX)   │
└────────┬────────┘
         │ (DMX512)
         ▼
┌─────────────────┐
│  Moving Head    │
│  Light Fixture  │
└─────────────────┘
```

### 3.3 Inter-Process Communication

**Mechanism**: Multiprocessing Shared Array
- Type: `ctypes.c_int` array of size 10
- Synchronization: Lock-free (array indices are independently read/written)
- Memory Layout:
  - Index 0: Tilt axis value (0-255)
  - Index 1: Pan axis value (0-255)
  - Index 2: Zoom axis value (0-255)
  - Index 3: Reserved axis value
  - Indices 4-7: Button states (0/1)
  - Indices 8-9: Trigger flags (set to 1 on press, cleared after read)

**Process Lifecycle**:
1. Main process creates shared array
2. Spawns input process with array reference
3. Spawns DMX process with array reference
4. Both processes run concurrently
5. Main process waits for both to complete (join)

## 4. Technology Stack

### Programming Language
- **Python 3.x**: Primary implementation language

### Core Libraries

#### Input Handling
- **evdev** (python-evdev): Linux input device event handling
  - Device access via `/dev/input/`
  - Event categorization and filtering
  - Support for absolute axes and button events

#### DMX Communication
- **pyudmx**: Python wrapper for USB DMX controllers
  - Support for Anyma-compatible USB DMX interfaces
  - Multi-channel DMX transmission (512 channels)
  - USB communication abstraction

#### Process Management
- **multiprocessing** (Python standard library):
  - Process creation and management
  - Shared memory via `multiprocessing.Array`
  - Process synchronization (Barrier - defined but unused)

#### Utilities
- **ctypes** (Python standard library): C-compatible data types for shared memory
- **time** (Python standard library): Sleep and timing control

### Hardware Dependencies

#### Input Device
- **Compatible Joystick/Gamepad**: 
  - Example: Sony PlayStation 4 DualShock controller
  - Requirements: Linux input subsystem support
  - Connection: USB or Bluetooth
  - Device path: `/dev/input/event4` (configurable)

#### DMX Controller
- **USB DMX Interface**:
  - Type: Anyma uDMX or compatible device
  - Protocol: DMX512
  - Channels: 512 (full DMX universe)
  - Connection: USB

#### Target Fixture
- **Moving Head Light**:
  - DMX Channel Requirements:
    - Channel 1: Pan (coarse)
    - Channel 2: Pan (fine) - not used
    - Channel 3: Tilt (coarse)
    - Channel 4: Tilt (fine) - not used
    - Channel 6: Zoom
    - Channel 8: Dimmer
    - Channel 13: Shutter/Strobe

### Operating System
- **Linux**: Required for evdev input subsystem
- **Kernel Requirements**: Input device support, USB support

## 5. DMX Channel Mapping

The system controls a Moving Head fixture using the following DMX channel layout:

| Channel | Function | Source | Range | Notes |
|---------|----------|--------|-------|-------|
| 1 | Pan (Coarse) | Event code 0 (array[1]) | 0-255 | Labeled ABS_Z in code |
| 2 | Pan (Fine) | - | 127 | Fixed, not used |
| 3 | Tilt (Coarse) | Event code 1 (array[0]) | 0-255 | Labeled ABS_Y in code |
| 4 | Tilt (Fine) | - | 127 | Fixed, not used |
| 6 | Zoom | Event code 4 (array[2]) | 0-255 | Labeled ABS_RY in code |
| 8 | Dimmer | Button toggle (BTN_TL) | 0/100 | Light intensity |
| 13 | Shutter/Strobe | Button toggle (BTN_TL) | 0/255 | Shutter open/close |

## 6. Control Algorithm

### Movement Control (Pan/Tilt)

The system implements a **velocity-based control** scheme:

1. **Dead Zone**: Center position (127) ±10 units
   - Prevents unintended movement from joystick drift
   - No movement when joystick is near center

2. **Speed Calculation**:
   ```
   For positive direction (value > 137):
     speed = (value - 137) * 0.05
   
   For negative direction (value < 117):
     speed = (117 - value) * 0.05
   ```

3. **Position Update**:
   ```
   new_position = current_position + speed (or - speed)
   Clamp to range [0, 255]
   ```

4. **Update Rate**: 200ms (5 Hz)

### Zoom Control

Similar velocity-based control with higher sensitivity:
- Speed multiplier: 0.2 (4x faster than pan/tilt)
- Dead zone: Same as pan/tilt (±10 units)

### Light Toggle

Button-triggered state machine:
- Button TL (L1): Toggle light on/off
- State tracking: `light_on` boolean
- On state: Dimmer=100, Shutter=255
- Off state: Dimmer=0, Shutter=0

## 7. Design Patterns

### 7.1 Multi-Process Architecture
**Pattern**: Separation of Concerns
- Input capture isolated from output control
- Enables true parallel processing
- Prevents input blocking from DMX operations

### 7.2 Shared Memory Communication
**Pattern**: Producer-Consumer with Shared State
- Input process (producer) writes state
- DMX process (consumer) reads state
- Lock-free due to independent array indices

### 7.3 State Machine
**Pattern**: Finite State Machine (for light toggle)
- States: On/Off
- Transition: Button press event
- State persistence across control loop iterations

## 8. Extensibility Points

### 8.1 Adding New Input Devices
- Modify `device_path` variable in `input_process`
- Add additional event code mappings as needed
- Extend shared array if more inputs required

### 8.2 Supporting Different Fixtures
- Modify DMX channel mapping in `mh_pan_tilt` function
- Adjust `cv` array indices for fixture's DMX profile
- Update channel count if needed (currently supports 512)

### 8.3 Adding New Controls
- Map additional buttons/axes in `input_process`
- Add corresponding shared array indices
- Implement control logic in `dmx_process`
- Update DMX output in control loop

### 8.4 Adjusting Control Behavior
- Modify speed multipliers (currently 0.05 for pan/tilt, 0.2 for zoom)
- Adjust dead zone threshold (currently ±10)
- Change update rate (currently 200ms)

## 9. Limitations and Considerations

### 9.1 Current Limitations
- **Single Device**: Hardcoded to `/dev/input/event4`
- **Single Fixture**: Controls one moving head on fixed DMX address
- **No Configuration**: All parameters hardcoded in source
- **Limited Error Handling**: Minimal exception handling or recovery
- **No Calibration**: No joystick calibration or dead zone adjustment
- **Unused Features**: High-resolution position tracking defined but not used

### 9.2 Performance Considerations
- **Update Rate**: 200ms (5 Hz) limits smoothness of movement
- **DMX Bandwidth**: Single universe (512 channels) - adequate for most setups
- **CPU Usage**: Minimal due to event-driven input and low update rate
- **Latency**: ~200ms minimum from input to DMX output

### 9.3 Platform Dependencies
- **Linux-Specific**: Requires evdev subsystem (not portable to Windows/macOS)
- **Device Permissions**: Requires read access to `/dev/input/` devices
- **USB Access**: Requires permissions for USB DMX device

## 10. Security and Safety

### 10.1 Security Considerations
- **Device Access**: Requires elevated permissions or udev rules for input devices
- **USB Access**: Direct USB device access - ensure trusted hardware only
- **No Authentication**: No access control on DMX output
- **No Validation**: Limited input validation on joystick values

### 10.2 Safety Considerations
- **Lighting Safety**: Rapid movements could cause fixture damage or safety hazards
- **Position Limits**: Software limits prevent overdriving (0-255 bounds)
- **Emergency Stop**: None implemented - consider adding kill switch
- **Initialization**: Starts at center position (127, 127) for safe startup

## 11. Deployment

### 11.1 Prerequisites
```bash
# Install system packages
sudo apt-get install python3 python3-pip

# Install Python dependencies
pip3 install evdev pyudmx
```

### 11.2 Device Setup
1. Connect joystick via USB or Bluetooth
2. Identify device path: `ls /dev/input/event*`
3. Update `device_path` in main.py if not event4
4. Set permissions: `sudo chmod +r /dev/input/event4`

5. Connect USB DMX controller
6. Verify detection: `lsusb` (look for Anyma device)

7. Connect DMX controller to moving head fixture
8. Configure fixture to DMX address 1 (or adjust code)

### 11.3 Running
```bash
python3 main.py
```

### 11.4 Integration with QLC+
- Configure QLC+ to receive DMX from software (not required for basic operation)
- VIDX sends DMX directly to hardware controller
- Can run alongside QLC+ for additional control or monitoring

## 12. Future Enhancements

### 12.1 Potential Improvements
- **Configuration File**: YAML/JSON configuration for device paths, mappings, and parameters
- **Auto-Discovery**: Automatic joystick and DMX device detection
- **Web Interface**: Browser-based monitoring and configuration
- **Profile System**: Support for different fixture profiles
- **High-Res Mode**: Enable 16-bit pan/tilt using `high_res` class
- **Recording/Playback**: Record movement sequences for automation
- **Multiple Fixtures**: Control multiple fixtures simultaneously
- **Error Handling**: Robust exception handling and device reconnection
- **Logging**: Comprehensive logging for debugging and monitoring
- **GUI**: Graphical configuration and status display

### 12.2 Advanced Features
- **Smooth Interpolation**: Smoother movement with interpolation between updates
- **Acceleration Curves**: Non-linear speed curves for more natural control
- **Presets**: Store and recall position/state presets
- **Effects**: Built-in effects (circle, figure-8, etc.)
- **OSC Support**: Network control via Open Sound Control protocol
- **MIDI Support**: Additional control via MIDI devices

## 13. Architecture Diagrams

### 13.1 Component Diagram
```
┌─────────────────────────────────────────────────────────────┐
│                        VIDX System                           │
│                                                              │
│  ┌────────────────────┐         ┌─────────────────────┐     │
│  │  Input Process     │         │   DMX Process       │     │
│  │                    │         │                     │     │
│  │ ┌────────────────┐ │         │ ┌─────────────────┐ │     │
│  │ │ Event Reader   │ │         │ │ Control Loop    │ │     │
│  │ └────────────────┘ │         │ └─────────────────┘ │     │
│  │         │          │         │          │          │     │
│  │         ▼          │         │          ▼          │     │
│  │ ┌────────────────┐ │         │ ┌─────────────────┐ │     │
│  │ │ Event Filter   │ │         │ │ Speed Calculator│ │     │
│  │ └────────────────┘ │         │ └─────────────────┘ │     │
│  │         │          │         │          │          │     │
│  │         ▼          │         │          ▼          │     │
│  │ ┌────────────────┐ │         │ ┌─────────────────┐ │     │
│  │ │ Value Writer   │ │         │ │ DMX Sender      │ │     │
│  │ └────────────────┘ │         │ └─────────────────┘ │     │
│  └──────────┬─────────┘         └──────────┬──────────┘     │
│             │                              │                │
│             └──────────┐      ┌────────────┘                │
│                        ▼      ▼                             │
│              ┌───────────────────────┐                      │
│              │   Shared Memory       │                      │
│              │   Array (10 ints)     │                      │
│              └───────────────────────┘                      │
│                                                              │
└─────────────────────────────────────────────────────────────┘
         ▲                                         │
         │                                         ▼
┌────────────────┐                        ┌────────────────┐
│  Joystick      │                        │  DMX Hardware  │
│  /dev/input    │                        │  (USB)         │
└────────────────┘                        └────────────────┘
                                                   │
                                                   ▼
                                          ┌────────────────┐
                                          │  Moving Head   │
                                          │  Fixture       │
                                          └────────────────┘
```

### 13.2 Process Flow
```
Main Process
    │
    ├── Create Shared Array
    │
    ├── Spawn Input Process ────────┐
    │                                │
    ├── Spawn DMX Process ──────────┼────┐
    │                               │    │
    └── Wait (join) ◄───────────────┘    │
                                         │
    Input Process                        │    DMX Process
         │                               │         │
         ▼                               │         ▼
    Open /dev/input/event4               │    Wait for initial values
         │                               │         │
         ▼                               │         ▼
    ┌─────────────────┐                 │    Open DMX device
    │  Read Loop      │                 │         │
    │  (Event-driven) │                 │         ▼
    └─────────────────┘                 │    ┌─────────────────┐
         │                               │    │  Control Loop   │
         ├── Read Event                  │    │  (200ms timer)  │
         ├── Categorize                  │    └─────────────────┘
         ├── Map to Index                │         │
         ├── Write to Array ────────────►└─────────┼── Read Array
         └── (repeat)                              ├── Calculate Speed
                                                   ├── Update Position
                                                   ├── Send DMX
                                                   └── (repeat)
```

## 14. Conclusion

VIDX provides a specialized, lightweight solution for controlling DMX-based moving head lighting fixtures via game controllers. Its multi-process architecture enables responsive input handling while maintaining consistent DMX output. The system is designed for simplicity and directness, trading configuration flexibility for straightforward deployment and minimal dependencies.

The velocity-based control scheme offers intuitive operation, where joystick position controls movement speed rather than absolute position - a natural mapping for manual lighting control. While currently limited in scope and configuration options, the architecture provides clear extensibility points for future enhancements.

This architecture is well-suited for:
- Live performance lighting control
- DJ setups requiring manual light manipulation
- Educational environments learning DMX control
- Prototyping lighting effects and movements
- Integration with broader lighting control systems (QLC+)

For production use, consider addressing the identified limitations around configuration, error handling, and device auto-discovery to improve robustness and usability.
