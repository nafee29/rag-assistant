---
title: LR-315 Operator Manual
version: 1
effective: 2025-02-01
owner: Product
---
# Safety
Only trained operators may enter the robot cell. After switching off, wait at least 12 minutes before opening the controller cabinet, because the capacitors stay charged. In manual mode the arm moves no faster than 180 millimetres a second.

The safety fence must stand at least 2260 millimetres from the centre of the base. Never stand under a raised arm, even when it is paused.

# Technical data
| Property | Value |
|---|---|
| Maximum payload | 25 kg |
| Reach | 1810 mm |
| Weight without cabinet | 265 kg |
| Repeatability | 0.05 mm |
| Maximum tool speed | 2.3 m/s |
| Power use at full load | 3.6 kW |
| Noise level | 67 dB |
| Protection rating | IP65 |
| Storage temperature | -11 to 55 C |

# Installation
Bolt the base to a concrete floor at least 130 millimetres thick. Tighten the base bolts to 115 newton metres in a cross pattern. The floor may slope by no more than 8 millimetres per metre.

Leave 30 centimetres free behind the controller cabinet for cooling air. The cable between arm and cabinet may be up to 37 metres long. Connect the mains supply last.

# First start
Release the emergency stop, switch on the cabinet and wait for the green light. Move each joint by hand guiding to its zero mark. Run the warm-up program for 25 minutes before the first production cycle, and for longer when the hall is below 10 degrees.

# Error codes
The pendant shows the code and stores it in the event log.

| Code | Meaning | What to do |
|---|---|---|
| E-3101 | Pendant not responding | Unplug the pendant for 10 seconds and plug it in again |
| E-3102 | Collision detected | Move the arm clear by hand guiding, then confirm on the pendant |
| E-3103 | Drive supply voltage too high | Measure the mains supply and fit the braking resistor |
| E-3104 | Payload higher than configured | Weigh the tool and part, then correct the load settings |
| E-3105 | Network connection to cell lost | Check the switch port and restart the fieldbus module |
| E-3106 | Controller battery low | Replace the battery with the cabinet switched on |
| E-3107 | Gripper pressure too low | Check the air supply and replace the seal on the gripper valve |
| E-3108 | Joint 2 motor over temperature | Let the arm cool for 30 minutes and clean the fan filter |
| E-3109 | Joint 4 encoder signal lost | Reseat the encoder cable at the elbow connector |
| E-3110 | Brake release failed | Do not move the arm; have the brake coil replaced |
| E-3111 | Tool centre point not calibrated | Run the four-point calibration from the setup menu |
| E-3112 | Emergency stop circuit open | Release every stop button and press reset on the cabinet |
| E-3113 | Program checksum mismatch | Restore the program from the last backup |
| E-3114 | Lubricant level low | Refill the gearbox through the upper port |
| E-3115 | Axis limit reached | Jog the joint back inside its range at low speed |
| E-3116 | Safety scanner lens dirty | Wipe the scanner window with a dry lint-free cloth |

# Maintenance
| Task | Interval in operating hours |
|---|---|
| Replace the cooling fan filter | 1,000 |
| Change the gearbox oil | 11,000 |
| Check the brake on every joint | 4,500 |
| Tighten the base bolts | 5,500 |
| Replace the controller battery | 6,500 |
| Inspect the cable harness | 5,500 |

Record every service in the log at the back of the cabinet door. Work on the brakes may only be done by Larkfield service staff.

# Spare parts
| Part | Order number |
|---|---|
| Gripper seal kit | 315-GSK-4345 |
| Cooling fan filter | 315-CFF-5189 |
| Encoder cable | 315-ENC-2025 |
| Controller battery | 315-BAT-3755 |
| Brake coil | 315-BRK-5756 |
| Teach pendant | 315-TPD-7216 |
| Gearbox oil, 1 litre | 315-OIL-2176 |
| Safety scanner window | 315-SSW-3497 |
| Wrist flange | 315-WFL-9799 |
| Main contactor | 315-MCT-9270 |

# Moving and disposal
Lift the arm only at the two marked eyes, with slings rated for 530 kg or more. Fold the arm into its transport position first. Return worn batteries and oil to depot G16.
