import evdev
import cv2
import threading
import time
from flask import Flask, Response, render_template_string
from gpiozero import Robot, Motor, PWMOutputDevice
from evdev import InputDevice, ecodes

# ==========================================
#      CONFIG & GLOBALS
# ==========================================
SPEED_LEVELS = [0.15, 0.30, 0.45, 0.60, 0.80, 1.0] 

robot_state = {
    "gear": 3,              # Start at index 2 (45%)
    "speed_val": "45%",     # Display string
    "motor_a": 0, "motor_b": 0, 
    "motor_c": 0, "motor_d": 0,
    "c_status": "Hold", "d_status": "Hold",
    "drive_status": "Idle"
}

app = Flask(__name__)

# --- CAMERA ---
try:
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
except: camera = None

# --- HARDWARE SETUP ---
rover = Robot(left=(17, 27), right=(22, 23))
pwm_l = PWMOutputDevice(4); pwm_r = PWMOutputDevice(25)
pwm_l.value = 1.0; pwm_r.value = 1.0

arm = Motor(forward=5, backward=6)    # Motor C
claw = Motor(forward=13, backward=26) # Motor D

# ==========================================
#      CONTROLLER LOGIC (UPDATED)
# ==========================================
def controller_thread():
    print("🎮 SEARCHING FOR CONTROLLER...")
    path = None
    
    while path is None:
        try:
            for dev in [evdev.InputDevice(p) for p in evdev.list_devices()]:
                if any(x in dev.name for x in ["Xbox", "G325", "Gamepad", "Ant"]):
                    path = dev.path
                    print(f"✅ CONNECTED: {dev.name}")
                    break
        except: pass
        if not path: time.sleep(1)

    gamepad = InputDevice(path)
    current_gear = 2 
    dpad_x = 0; dpad_y = 0
    
    def map_stick(val):
        center = 32768
        if abs(val - center) < 6000: return 0
        return -((val - center) / 32768.0)

    def update_drive():
        speed = SPEED_LEVELS[current_gear]
        pwm_l.value = speed; pwm_r.value = speed
        
        fwd = -dpad_y 
        turn = dpad_x
        
        left = max(min(fwd + turn, 1), -1)
        right = max(min(fwd - turn, 1), -1)
        
        rover.value = (left, right)
        robot_state["motor_a"] = round(left * speed, 2)
        robot_state["motor_b"] = round(right * speed, 2)
        robot_state["drive_status"] = "DRIVING" if (left!=0 or right!=0) else "IDLE"

    # --- MAIN EVENT LOOP ---
    for event in gamepad.read_loop():
        
        # 1. BUTTONS (Gear Shifting)
        if event.type == ecodes.EV_KEY and event.value == 1: 
            
            # SHIFT UP (Code 309)
            if event.code == 309: 
                if current_gear < 5:
                    current_gear += 1
                    print(f"⚙️ SHIFT UP: {int(SPEED_LEVELS[current_gear]*100)}%")
            
            # SHIFT DOWN (Code 308)
            elif event.code == 308:
                if current_gear > 0:
                    current_gear -= 1
                    print(f"⚙️ SHIFT DOWN: {int(SPEED_LEVELS[current_gear]*100)}%")

            robot_state["gear"] = current_gear + 1
            robot_state["speed_val"] = f"{int(SPEED_LEVELS[current_gear]*100)}%"
            update_drive()

        # 2. D-PAD (Driving)
        elif event.type == ecodes.EV_ABS:
            if event.code == ecodes.ABS_HAT0Y: 
                dpad_y = event.value; update_drive()
            elif event.code == ecodes.ABS_HAT0X: 
                dpad_x = event.value; update_drive()

            # 3. LEFT STICK (Motor C - Arm)
            elif event.code == ecodes.ABS_Y:
                val = map_stick(event.value)
                robot_state["motor_c"] = round(val, 2)
                if val > 0: arm.forward(val); robot_state["c_status"]="⬆️ LIFT"
                elif val < 0: arm.backward(abs(val)); robot_state["c_status"]="⬇️ DROP"
                else: arm.stop(); robot_state["c_status"]="Hold"

            # 4. RIGHT STICK (Motor D - Claw)
            elif event.code == ecodes.ABS_RY:
                val = map_stick(event.value)
                robot_state["motor_d"] = round(val, 2)
                if val > 0: claw.forward(val); robot_state["d_status"]="🔒 CLOSE"
                elif val < 0: claw.backward(abs(val)); robot_state["d_status"]="🔓 OPEN"
                else: claw.stop(); robot_state["d_status"]="Hold"

# ==========================================
#      WEB DASHBOARD
# ==========================================
HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Rover Command</title>
    <style>
        body { background-color: #0d0d0d; color: #00ff00; font-family: 'Courier New', monospace; text-align: center; margin: 0; }
        .container { max-width: 700px; margin: auto; padding: 10px; }
        .gear-box { border: 2px solid #00ff00; padding: 10px; margin-bottom: 10px; background: #111; }
        .gear-val { font-size: 40px; font-weight: bold; color: yellow; }
        .video-feed { border: 2px solid #444; width: 100%; height: auto; background: #000; }
        .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
        .card { background: #1a1a1a; border: 1px solid #333; padding: 10px; border-radius: 5px; }
        .val { font-size: 24px; font-weight: bold; margin-top: 5px; }
        .idle { color: #555; }
    </style>
    <script>
        setInterval(() => {
            fetch('/status').then(r => r.json()).then(d => {
                document.getElementById('gear_num').innerText = d.gear;
                document.getElementById('speed_pct').innerText = d.speed_val;
                document.getElementById('mA').innerText = d.motor_a;
                document.getElementById('mB').innerText = d.motor_b;
                document.getElementById('mC').innerText = d.motor_c;
                document.getElementById('mD').innerText = d.motor_d;
                document.getElementById('stC').innerText = d.c_status;
                document.getElementById('stD').innerText = d.d_status;
                document.getElementById('drive_st').innerText = d.drive_status;
            });
        }, 100);
    </script>
</head>
<body>
    <div class="container">
        <div class="gear-box">
            <div style="font-size:14px; color:#888">SPEED LEVEL (308/309)</div>
            <div>
                <span id="gear_num" class="gear-val">--</span> <span style="font-size:20px; color:#666">/ 6</span>
                <br><span id="speed_pct" style="color:#fff">--%</span>
            </div>
        </div>
        <img src="/video_feed" class="video-feed">
        <div class="grid">
            <div class="card">
                <h3>DRIVE (D-PAD)</h3>
                <div id="drive_st" class="val idle">IDLE</div>
                <div style="font-size:12px; margin-top:5px;">L: <span id="mA">0</span> | R: <span id="mB">0</span></div>
            </div>
            <div class="card">
                <h3>ARM (L-STICK)</h3>
                <div id="stC" class="val" style="color:cyan">Hold</div>
                <div id="mC" style="font-size:14px; color:#666">0</div>
            </div>
            <div class="card">
                <h3>CLAW (R-STICK)</h3>
                <div id="stD" class="val" style="color:magenta">Hold</div>
                <div id="mD" style="font-size:14px; color:#666">0</div>
            </div>
        </div>
    </div>
</body>
</html>
"""

@app.route('/')
def index(): return render_template_string(HTML)
@app.route('/status')
def status(): return robot_state
@app.route('/video_feed')
def video():
    def gen():
        while True:
            if not camera: break
            _,f=camera.read(); yield(b'--frame\r\nContent-Type:image/jpeg\r\n\r\n'+cv2.imencode('.jpg',f,[int(cv2.IMWRITE_JPEG_QUALITY),30])[1].tobytes()+b'\r\n')
    return Response(gen(),mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    threading.Thread(target=controller_thread, daemon=True).start()
    app.run(host='0.0.0.0', port=5000)