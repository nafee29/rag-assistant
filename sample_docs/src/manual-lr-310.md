---
title: LR-310 Operator Manual
version: 1
effective: 2025-02-01
owner: Product
---
# Safety
Only trained operators may enter the robot cell. After switching off, wait at least 12 minutes before opening the controller cabinet, because the capacitors stay charged. In manual mode the arm moves no faster than 245 millimetres a second.

The safety fence must stand at least 2000 millimetres from the centre of the base. Never stand under a raised arm, even when it is paused.

# Technical data
| Property | Value |
|---|---|
| Maximum payload | 20 kg |
| Reach | 1650 mm |
| Weight without cabinet | 240 kg |
| Repeatability | 0.05 mm |
| Maximum tool speed | 2.4 m/s |
| Power use at full load | 3.2 kW |
| Noise level | 66 dB |
| Protection rating | IP65 |
| Storage temperature | -17 to 69 C |

# Installation
Bolt the base to a concrete floor at least 150 millimetres thick. Tighten the base bolts to 105 newton metres in a cross pattern. The floor may slope by no more than 2 millimetres per metre.

Leave 60 centimetres free behind the controller cabinet for cooling air. The cable between arm and cabinet may be up to 29 metres long. Connect the mains supply last.

# First start
Release the emergency stop, switch on the cabinet and wait for the green light. Move each joint by hand guiding to its zero mark. Run the warm-up program for 20 minutes before the first production cycle, and for longer when the hall is below 10 degrees.

# Error codes
The pendant shows the code and stores it in the event log.

| Code | Meaning | What to do |
|---|---|---|
| E-3101 | Tool centre point not calibrated | Run the four-point calibration from the setup menu |
| E-3102 | Collision detected | Move the arm clear by hand guiding, then confirm on the pendant |
| E-3103 | Program checksum mismatch | Restore the program from the last backup |
| E-3104 | Drive supply voltage too high | Measure the mains supply and fit the braking resistor |
| E-3105 | Safety scanner lens dirty | Wipe the scanner window with a dry lint-free cloth |
| E-3106 | Lubricant level low | Refill the gearbox through the upper port |
| E-3107 | Payload higher than configured | Weigh the tool and part, then correct the load settings |
| E-3108 | Controller battery low | Replace the battery with the cabinet switched on |
| E-3109 | Gripper pressure too low | Check the air supply and replace the seal on the gripper valve |
| E-3110 | Axis limit reached | Jog the joint back inside its range at low speed |
| E-3111 | Joint 2 motor over temperature | Let the arm cool for 30 minutes and clean the fan filter |
| E-3112 | Emergency stop circuit open | Release every stop button and press reset on the cabinet |
| E-3113 | Network connection to cell lost | Check the switch port and restart the fieldbus module |
| E-3114 | Pendant not responding | Unplug the pendant for 10 seconds and plug it in again |
| E-3115 | Joint 4 encoder signal lost | Reseat the encoder cable at the elbow connector |
| E-3116 | Brake release failed | Do not move the arm; have the brake coil replaced |

# Maintenance
| Task | Interval in operating hours |
|---|---|
| Replace the cooling fan filter | 7,500 |
| Change the gearbox oil | 2,000 |
| Check the brake on every joint | 4,000 |
| Tighten the base bolts | 10,000 |
| Replace the controller battery | 4,500 |
| Inspect the cable harness | 8,000 |

Record every service in the log at the back of the cabinet door. Work on the brakes may only be done by Larkfield service staff.

# Spare parts
| Part | Order number |
|---|---|
| Gripper seal kit | 310-GSK-4688 |
| Cooling fan filter | 310-CFF-7120 |
| Encoder cable | 310-ENC-5621 |
| Controller battery | 310-BAT-5901 |
| Brake coil | 310-BRK-2228 |
| Teach pendant | 310-TPD-8634 |
| Gearbox oil, 1 litre | 310-OIL-8766 |
| Safety scanner window | 310-SSW-8710 |
| Wrist flange | 310-WFL-3943 |
| Main contactor | 310-MCT-1488 |

# Moving and disposal
Lift the arm only at the two marked eyes, with slings rated for 480 kg or more. Fold the arm into its transport position first. Return worn batteries and oil to depot E21.
