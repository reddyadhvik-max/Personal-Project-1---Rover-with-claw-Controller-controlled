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
            if any(name in device.name for name in ["Xbox", "G325", "Gamepad", "Ant Esports"]):
                print(f"✅ FOUND: {device.name} at {device.path}")
                return device.path
    except Exception as e:
        print(f"Scan Error: {e}")
    return None

CONTROLLER_PATH = get_controller_path()

if CONTROLLER_PATH is None:
    print("❌ ERROR: No controller found! Is it paired?")
    sys.exit(1)

# ==========================================
#      2. HARDWARE SETUP
# ==========================================

# --- DRIVER 1: WHEELS (Speed Controlled) ---
class SpeedControlledRobot(Robot):
    def __init__(self, left, right, pwm_left, pwm_right):
        super().__init__(left=left, right=right)
        self.pwm_l = PWMOutputDevice(pwm_left)
        self.pwm_r = PWMOutputDevice(pwm_right)
        self.pwm_l.value = 1.0
        self.pwm_r.value = 1.0

    def set_speed(self, speed):
        self.pwm_l.value = speed
        self.pwm_r.value = speed

# Pins: Left(17,27, ENA=4) | Right(22,23, ENB=25)
rover = SpeedControlledRobot(left=(17, 27), right=(22, 23), pwm_left=4, pwm_right=25)

# --- DRIVER 2: ARM & CLAW ---
arm = Motor(forward=5, backward=6)
claw = Motor(forward=13, backward=26)

# ==========================================
#      3. MAIN CONTROL LOOP
# ==========================================

def stop_all():
    rover.stop()
    arm.stop()
    claw.stop()

def signal_handler(sig, frame):
    print("\n[Safe Stop] Shutting down motors...")
    stop_all()
    arm.close()
    claw.close()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

# --- DRIFT FIX: Increased deadzone to 8000 (was 4000) ---
def map_axis(value, deadzone=8000):
    center = 32768
    if abs(value - center) < deadzone:
        return 0
    return -((value - center) / 32768.0)

print(f"🚀 SYSTEM READY. Connected to {CONTROLLER_PATH}")
print("🎮 CONTROLS:")
print("   LEFT STICK  -> Drive (Anti-Drift Enabled)")
print("   RIGHT STICK -> Arm & Claw")
print("   BUTTON A    -> Turbo Mode")

try:
    gamepad = InputDevice(CONTROLLER_PATH)
    speed_multiplier = 0.5
    
    # State variables for mixing turn/speed
    current_speed = 0
    current_turn = 0

    for event in gamepad.read_loop():
        
        # --- BUTTONS ---
        if event.type == ecodes.EV_KEY:
            if event.code == ecodes.BTN_SOUTH and event.value == 1:
                if speed_multiplier == 0.5:
                    speed_multiplier = 1.0
                    print("!!! TURBO MODE (100%) !!!")
                else:
                    speed_multiplier = 0.5
                    print("... Precision Mode (50%) ...")
                rover.set_speed(speed_multiplier)

        # --- JOYSTICKS ---
        elif event.type == ecodes.EV_ABS:
            
            # LEFT STICK: Drive
            if event.code == ecodes.ABS_Y:
                current_speed = map_axis(event.value)
            
            elif event.code == ecodes.ABS_X:
                current_turn = map_axis(event.value) * -1 # Invert turn for natural feel

            # RIGHT STICK: Arm & Claw
            elif event.code == ecodes.ABS_RY:
                arm_val = map_axis(event.value)
                if arm_val > 0: arm.forward(arm_val)
                elif arm_val < 0: arm.backward(abs(arm_val))
                else: arm.stop()
            
            elif event.code == ecodes.ABS_RX:
                claw_val = map_axis(event.value)
                if claw_val > 0: claw.forward(claw_val)
                elif claw_val < 0: claw.backward(abs(claw_val))
                else: claw.stop()

            # --- MIXER LOGIC (Runs on every stick update) ---
            # If both are 0, force STOP immediately
            if current_speed == 0 and current_turn == 0:
                rover.stop()
            else:
                left = current_speed + current_turn
                right = current_speed - current_turn
                # Clamp values to -1.0 / 1.0
                left = max(min(left, 1), -1)
                right = max(min(right, 1), -1)
                rover.value = (left, right)

except Exception as e:
    print(f"CRITICAL ERROR: {e}")
    stop_all()