from .base import InputSource

EV_ABS = 3  # linux/input-event-codes.h
EV_KEY = 1
EV_SYN = 0
SYN_REPORT = 0  # ends each group of events that belong together

# evdev event code -> semantic control
ABS_CODES = {1: "tilt", 0: "pan", 4: "zoom", 5: "aux_axis"}
KEY_CODES = {
    304: "action_1",  # BTN_SOUTH
    305: "action_2",  # BTN_EAST
    307: "action_3",  # BTN_NORTH
    308: "action_4",  # BTN_WEST
    310: "light_toggle",  # BTN_TL
    311: "effect_toggle",  # BTN_TR
}


class EvdevSource(InputSource):
    name = "evdev"

    def __init__(self, device_path="/dev/input/event4"):
        self.device_path = device_path

    @staticmethod
    def translate(event_type, code):
        """Return the semantic control for an evdev event, or None."""
        if event_type == EV_ABS:
            return ABS_CODES.get(code)
        if event_type == EV_KEY:
            return KEY_CODES.get(code)
        return None

    def run(self, state):
        from evdev import InputDevice  # imported lazily: Linux/hardware only

        print("Input process started", flush=True)
        device = InputDevice(self.device_path)
        print(f"Device name: {device.name}", flush=True)
        print(f"Device info: {device.info}", flush=True)

        # Linux reports only changes, so a stick at rest would stay unknown without this.
        state.update([(control, device.absinfo(code).value) for code, control in ABS_CODES.items()
                      if control in ("pan", "tilt", "zoom")])

        changes = []
        for event in device.read_loop():
            control = self.translate(event.type, event.code)
            if control:
                changes.append((control, event.value))
            elif event.type == EV_SYN and event.code == SYN_REPORT and changes:
                state.update(changes)
                changes = []
