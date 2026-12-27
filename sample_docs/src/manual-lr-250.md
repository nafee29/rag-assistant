---
title: LR-250 Operator Manual
version: 1
effective: 2025-02-01
owner: Product
---
# Safety
Only trained operators may enter the robot cell. After switching off, wait at least 15 minutes before opening the controller cabinet, because the capacitors stay charged. In manual mode the arm moves no faster than 240 millimetres a second.

The safety fence must stand at least 2050 millimetres from the centre of the base. Never stand under a raised arm, even when it is paused.

# Technical data
| Property | Value |
|---|---|
| Maximum payload | 12 kg |
| Reach | 1300 mm |
| Weight without cabinet | 96 kg |
| Repeatability | 0.04 mm |
| Maximum tool speed | 2.1 m/s |
| Power use at full load | 1.8 kW |
| Noise level | 62 dB |
| Protection rating | IP65 |
| Storage temperature | -20 to 52 C |

# Installation
Bolt the base to a concrete floor at least 290 millimetres thick. Tighten the base bolts to 295 newton metres in a cross pattern. The floor may slope by no more than 3 millimetres per metre.

Leave 70 centimetres free behind the controller cabinet for cooling air. The cable between arm and cabinet may be up to 24 metres long. Connect the mains supply last.

# First start
Release the emergency stop, switch on the cabinet and wait for the green light. Move each joint by hand guiding to its zero mark. Run the warm-up program for 35 minutes before the first production cycle, and for longer when the hall is below 10 degrees.

# Error codes
The pendant shows the code and stores it in the event log.

| Code | Meaning | What to do |
|---|---|---|
| E-2101 | Axis limit reached | Jog the joint back inside its range at low speed |
| E-2102 | Joint 2 motor over temperature | Let the arm cool for 30 minutes and clean the fan filter |
| E-2103 | Pendant not responding | Unplug the pendant for 10 seconds and plug it in again |
| E-2104 | Tool centre point not calibrated | Run the four-point calibration from the setup menu |
| E-2105 | Safety scanner lens dirty | Wipe the scanner window with a dry lint-free cloth |
| E-2106 | Controller battery low | Replace the battery with the cabinet switched on |
| E-2107 | Payload higher than configured | Weigh the tool and part, then correct the load settings |
| E-2108 | Drive supply voltage too high | Measure the mains supply and fit the braking resistor |
| E-2109 | Collision detected | Move the arm clear by hand guiding, then confirm on the pendant |
| E-2110 | Gripper pressure too low | Check the air supply and replace the seal on the gripper valve |
| E-2111 | Network connection to cell lost | Check the switch port and restart the fieldbus module |
| E-2112 | Joint 4 encoder signal lost | Reseat the encoder cable at the elbow connector |
| E-2113 | Brake release failed | Do not move the arm; have the brake coil replaced |
| E-2114 | Lubricant level low | Refill the gearbox through the upper port |
| E-2115 | Emergency stop circuit open | Release every stop button and press reset on the cabinet |
| E-2116 | Program checksum mismatch | Restore the program from the last backup |

# Maintenance
| Task | Interval in operating hours |
|---|---|
| Replace the cooling fan filter | 3,000 |
| Change the gearbox oil | 10,500 |
| Check the brake on every joint | 4,000 |
| Tighten the base bolts | 9,500 |
| Replace the controller battery | 2,500 |
| Inspect the cable harness | 4,500 |

Record every service in the log at the back of the cabinet door. Work on the brakes may only be done by Larkfield service staff.

# Spare parts
| Part | Order number |
|---|---|
| Gripper seal kit | 250-GSK-7833 |
| Cooling fan filter | 250-CFF-3880 |
| Encoder cable | 250-ENC-5421 |
| Controller battery | 250-BAT-5710 |
| Brake coil | 250-BRK-8437 |
| Teach pendant | 250-TPD-9697 |
| Gearbox oil, 1 litre | 250-OIL-1537 |
| Safety scanner window | 250-SSW-3643 |
| Wrist flange | 250-WFL-3222 |
| Main contactor | 250-MCT-6985 |

# Moving and disposal
Lift the arm only at the two marked eyes, with slings rated for 192 kg or more. Fold the arm into its transport position first. Return worn batteries and oil to depot D63.
