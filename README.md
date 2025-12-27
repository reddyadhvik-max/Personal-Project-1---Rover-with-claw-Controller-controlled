# 🛰️ Quad-Motor FPV Rover with Robotic Arm

A Raspberry Pi 5-powered exploration rover featuring live FPV video streaming, real-time telemetry, and a custom web dashboard. This project replaces standard RC controls with a Python-based "Mission Control" system, offering a 6-speed digital gearbox and precision control over a 2-DOF robotic arm.

## 🌟 Features
* **Live FPV Feed:** Low-latency video streaming via Flask & OpenCV.
* **Web Dashboard:** Real-time display of speed, gear, motor status, and drive modes.
* **6-Speed Digital Gearbox:** Step-based speed control (15% to 100%) for precision driving.
* **Dual-Stick Manipulation:** Independent control of the robotic arm and claw.
* **Hardware mixing:** Custom mixing algorithm for differential steering using D-Pad inputs.

## 🛠️ Hardware Stack
* **Computer:** Raspberry Pi 5 (4GB/8GB)
* **Camera:** Logitech C270 USB Webcam
* **Controller:** Ant Esports G325 (or compatible Xbox/Generic Gamepad)
* **Driver:** L298N Motor Driver (x2)
* **Chassis:** 4-Wheel Drive Platform with 2-DOF Acrylic Arm
* **Power:** 2S/3S LiPo Battery or USB-C Power Bank (High Amperage)

## 🎮 Control Mapping
The rover uses a custom control scheme optimized for precision tasks:

| Input | Function | Description |
| :--- | :--- | :--- |
| **D-PAD** | **Drive Chassis** | Digital driving (Up/Down/Left/Right). |
| **Button 309 (R2/RB)** | **Shift UP** | Increase speed gear (+1). |
| **Button 308 (L2/LB)** | **Shift DOWN** | Decrease speed gear (-1). |
| **Left Joystick (Y)** | **Robotic Arm** | Lift arm Up / Drop arm Down. |
| **Right Joystick (Y)** | **Claw Grip** | Open / Close pinchers. |

## 🚀 Installation & Setup

### 1. Prerequisites
Ensure your Raspberry Pi is running Raspberry Pi OS (64-bit) and is connected to the internet.

```bash
sudo apt update
sudo apt install python3-opencv python3-flask -y
