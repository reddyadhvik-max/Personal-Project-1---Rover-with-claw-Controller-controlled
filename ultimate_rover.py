import evdev
from gpiozero import Robot, Motor, PWMOutputDevice
from evdev import InputDevice, ecodes
import signal
import sys

# ==========================================
#      1. AUTO-DETECT CONTROLLER
# ==========================================
def get_controller_path():
    print("Scanning for devices...")
    try:
        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
        for device in devices:
            # Check for common names of your controller
            if any(name in device.name for name in ["Xbox", "G325", "Gamepad", "Ant Esports"]):
                print(f"✅ FOUND: {device.name} at {device.path}")
                return device.path
    except Exception as e:
        print(f"Scan Error: {e}")
    return None

CONTROLLER_PATH = get_controller_path()

if CONTROLLER_PATH is None:
    print("❌ ERROR: No controller found! Is it paired?")
    print("Try running: sudo bluetoothctl -> connect <MAC_ADDRESS>")
    sys.exit(1)

# ==========================================
#      2. HARDWARE SETUP
# ==========================================

# --- DRIVER 1: WHEELS (With Speed Control) ---
class SpeedControlledRobot(Robot):
    def __init__(self, left, right, pwm_left, pwm_right):
        super().__init__(left=left, right=right)
        self.pwm_l = PWMOutputDevice(pwm_left)
        self.pwm_r = PWMOutputDevice(pwm_right)
        self.pwm_l.value = 1.0
        self.pwm_r.value = 1.0

    def set_speed(self, speed):
        # speed is 0.0 to 1.0
        self.pwm_l.value = speed
        self.pwm_r.value = speed

# Pins: Left(17,27, ENA=4) | Right(22,23, ENB=25)
rover = SpeedControlledRobot(left=(17, 27), right=(22, 23), pwm_left=4, pwm_right=25)

# --- DRIVER 2: ARM & CLAW ---
# Arm (Motor C): 5, 6
arm = Motor(forward=5, backward=6)

# Claw (Motor D): 13, 26
claw = Motor(forward=13, backward=26)

# ==========================================
#      3. MAIN CONTROL LOOP
# ==========================================

def signal_handler(sig, frame):
    print("\n[Safe Stop] Shutting down motors...")
    rover.stop()
    arm.close()
    claw.close()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

def map_axis(value, deadzone=4000):
    """Maps 0-65535 stick input to -1.0 to 1.0"""
    center = 32768
    if abs(value - center) < deadzone:
        return 0
    return -((value - center) / 32768.0) # Invert so Up is Positive

print(f"🚀 SYSTEM READY. Connected to {CONTROLLER_PATH}")
print("🎮 CONTROLS:")
print("   LEFT STICK  -> Drive")
print("   RIGHT STICK -> Arm (Up/Down) & Claw (Left/Right)")
print("   BUTTON A    -> Toggle Turbo Mode")

try:
    gamepad = InputDevice(CONTROLLER_PATH)
    speed_multiplier = 0.5  # Start safe (50% speed)

    for event in gamepad.read_loop():
        
        # --- BUTTONS ---
        if event.type == ecodes.EV_KEY:
            # Button A (BTN_SOUTH) toggles speed
            if event.code == ecodes.BTN_SOUTH and event.value == 1:
                if speed_multiplier == 0.5:
                    speed_multiplier = 1.0
                    print("!!! TURBO MODE (100%) !!!")
                else:
                    speed_multiplier = 0.5
                    print("... Precision Mode (50%) ...")
                rover.set_speed(speed_multiplier)

        # --- JOYSTICKS ---
        if event.type == ecodes.EV_ABS:
            
            # LEFT STICK: Drive
            if event.code == ecodes.ABS_Y:
                speed = map_axis(event.value)
                if speed > 0: rover.forward(speed)
                elif speed < 0: rover.backward(abs(speed))
                else: rover.stop()

            elif event.code == ecodes.ABS_X:
                turn = map_axis(event.value)
                if turn > 0: rover.right(turn)
                elif turn < 0: rover.left(abs(turn))

            # RIGHT STICK: Arm & Claw
            elif event.code in [ecodes.ABS_RY, ecodes.ABS_RZ]: # Arm
                arm_val = map_axis(event.value)
                if arm_val > 0: arm.forward(arm_val)
                elif arm_val < 0: arm.backward(abs(arm_val))
                else: arm.stop()
            
            elif event.code == ecodes.ABS_RX: # Claw
                claw_val = map_axis(event.value)
                if claw_val > 0: claw.forward(claw_val)
                elif claw_val < 0: claw.backward(abs(claw_val))
                else: claw.stop()

except Exception as e:
    print(f"CRITICAL ERROR: {e}")
    rover.stop()