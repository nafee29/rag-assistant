---
title: LR-350 Operator Manual
version: 1
effective: 2025-02-01
owner: Product
---
# Safety
Only trained operators may enter the robot cell. After switching off, wait at least 5 minutes before opening the controller cabinet, because the capacitors stay charged. In manual mode the arm moves no faster than 155 millimetres a second.

The safety fence must stand at least 2650 millimetres from the centre of the base. Never stand under a raised arm, even when it is paused.

# Technical data
| Property | Value |
|---|---|
| Maximum payload | 45 kg |
| Reach | 2050 mm |
| Weight without cabinet | 410 kg |
| Repeatability | 0.06 mm |
| Maximum tool speed | 2.2 m/s |
| Power use at full load | 5.5 kW |
| Noise level | 70 dB |
| Protection rating | IP67 |
| Storage temperature | -26 to 57 C |

# Installation
Bolt the base to a concrete floor at least 240 millimetres thick. Tighten the base bolts to 160 newton metres in a cross pattern. The floor may slope by no more than 6 millimetres per metre.

Leave 65 centimetres free behind the controller cabinet for cooling air. The cable between arm and cabinet may be up to 22 metres long. Connect the mains supply last.

# First start
Release the emergency stop, switch on the cabinet and wait for the green light. Move each joint by hand guiding to its zero mark. Run the warm-up program for 30 minutes before the first production cycle, and for longer when the hall is below 10 degrees.

# Error codes
The pendant shows the code and stores it in the event log.

| Code | Meaning | What to do |
|---|---|---|
| E-3101 | Safety scanner lens dirty | Wipe the scanner window with a dry lint-free cloth |
| E-3102 | Collision detected | Move the arm clear by hand guiding, then confirm on the pendant |
| E-3103 | Controller battery low | Replace the battery with the cabinet switched on |
| E-3104 | Joint 4 encoder signal lost | Reseat the encoder cable at the elbow connector |
| E-3105 | Axis limit reached | Jog the joint back inside its range at low speed |
| E-3106 | Pendant not responding | Unplug the pendant for 10 seconds and plug it in again |
| E-3107 | Drive supply voltage too high | Measure the mains supply and fit the braking resistor |
| E-3108 | Lubricant level low | Refill the gearbox through the upper port |
| E-3109 | Tool centre point not calibrated | Run the four-point calibration from the setup menu |
| E-3110 | Brake release failed | Do not move the arm; have the brake coil replaced |
| E-3111 | Emergency stop circuit open | Release every stop button and press reset on the cabinet |
| E-3112 | Gripper pressure too low | Check the air supply and replace the seal on the gripper valve |
| E-3113 | Network connection to cell lost | Check the switch port and restart the fieldbus module |
| E-3114 | Program checksum mismatch | Restore the program from the last backup |
| E-3115 | Joint 2 motor over temperature | Let the arm cool for 30 minutes and clean the fan filter |
| E-3116 | Payload higher than configured | Weigh the tool and part, then correct the load settings |

# Maintenance
| Task | Interval in operating hours |
|---|---|
| Replace the cooling fan filter | 10,000 |
| Change the gearbox oil | 3,500 |
| Check the brake on every joint | 3,500 |
| Tighten the base bolts | 11,000 |
| Replace the controller battery | 8,500 |
| Inspect the cable harness | 8,500 |

Record every service in the log at the back of the cabinet door. Work on the brakes may only be done by Larkfield service staff.

# Spare parts
| Part | Order number |
|---|---|
| Gripper seal kit | 350-GSK-7759 |
| Cooling fan filter | 350-CFF-8316 |
| Encoder cable | 350-ENC-7225 |
| Controller battery | 350-BAT-8965 |
| Brake coil | 350-BRK-6459 |
| Teach pendant | 350-TPD-3245 |
| Gearbox oil, 1 litre | 350-OIL-4236 |
| Safety scanner window | 350-SSW-4541 |
| Wrist flange | 350-WFL-4270 |
| Main contactor | 350-MCT-2653 |

# Moving and disposal
Lift the arm only at the two marked eyes, with slings rated for 820 kg or more. Fold the arm into its transport position first. Return worn batteries and oil to depot G52.
