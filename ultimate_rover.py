import evdev
from gpiozero import Robot, Motor, PWMOutputDevice
from evdev import InputDevice, ecodes
import signal
import sys

# ==========================================
#      1. HARDWARE CONFIGURATION
# ==========================================

# CONTROLLER PATH
# Run 'ls /dev/input/' to verify if it's event2, event3, etc.
CONTROLLER_PATH = "/dev/input/event3"

# --- DRIVER 1: WHEELS (With Speed Control) ---
# We use a custom Robot setup to include the Enable Pins (PWM)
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

# GPIO Pins from The Table
# Left: 17/27, Right: 22/23. ENA: 4, ENB: 25
rover = SpeedControlledRobot(left=(17, 27), right=(22, 23), pwm_left=4, pwm_right=25)

# --- DRIVER 2: ARM & CLAW (Simple Control) ---
# Arm (Motor C): 5, 6
arm = Motor(forward=5, backward=6)

# Claw (Motor D): 13, 26
claw = Motor(forward=13, backward=26)

# ==========================================
#      2. MAIN LOGIC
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
    return -((value - center) / 32768.0) # Invert for Up=Positive

print(f"Connecting to Controller at {CONTROLLER_PATH}...")

try:
    gamepad = InputDevice(CONTROLLER_PATH)
    print(f"SUCCESS: Connected to {gamepad.name}")
    print(">>> LEFT STICK: Drive (Speed Controlled)")
    print(">>> RIGHT STICK: Arm & Claw")
    print(">>> BUTTON A: Turbo Mode (Toggle)")

    speed_multiplier = 0.5  # Start at 50% max speed

    for event in gamepad.read_loop():
        # --- BUTTONS ---
        if event.type == ecodes.EV_KEY:
            if event.code == ecodes.BTN_SOUTH and event.value == 1:
                # Toggle Speed
                if speed_multiplier == 0.5:
                    speed_multiplier = 1.0
                    print("!!! TURBO MODE (100%) !!!")
                else:
                    speed_multiplier = 0.5
                    print("... Precision Mode (50%) ...")
                rover.set_speed(speed_multiplier)

        # --- JOYSTICKS ---
        if event.type == ecodes.EV_ABS:
            # LEFT STICK (Drive)
            if event.code == ecodes.ABS_Y:
                speed = map_axis(event.value)
                # Tank drive logic or simple Forward/Back?
                # Let's do simple Forward/Back for Left Stick Y
                if speed > 0:
                    rover.forward(speed)
                elif speed < 0:
                    rover.backward(abs(speed))
                else:
                    rover.stop()

            elif event.code == ecodes.ABS_X:
                turn = map_axis(event.value)
                if turn > 0:
                    rover.right(turn)
                elif turn < 0:
                    rover.left(abs(turn))
                
            # RIGHT STICK (Arm & Claw)
            # Y-Axis -> Arm (Motor C)
            if event.code in [ecodes.ABS_RY, ecodes.ABS_RZ]:
                arm_val = map_axis(event.value)
                if arm_val > 0: arm.forward(arm_val)
                elif arm_val < 0: arm.backward(abs(arm_val))
                else: arm.stop()
            
            # X-Axis -> Claw (Motor D)
            elif event.code == ecodes.ABS_RX:
                claw_val = map_axis(event.value)
                if claw_val > 0: claw.forward(claw_val)
                elif claw_val < 0: claw.backward(abs(claw_val))
                else: claw.stop()

except FileNotFoundError:
    print(f"ERROR: Controller missing at {CONTROLLER_PATH}")
except Exception as e:
    print(f"Error: {e}")