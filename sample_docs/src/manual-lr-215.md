---
title: LR-215 Operator Manual
version: 1
effective: 2025-02-01
owner: Product
---
# Safety
Only trained operators may enter the robot cell. After switching off, wait at least 10 minutes before opening the controller cabinet, because the capacitors stay charged. In manual mode the arm moves no faster than 185 millimetres a second.

The safety fence must stand at least 1770 millimetres from the centre of the base. Never stand under a raised arm, even when it is paused.

# Technical data
| Property | Value |
|---|---|
| Maximum payload | 8 kg |
| Reach | 1020 mm |
| Weight without cabinet | 55 kg |
| Repeatability | 0.03 mm |
| Maximum tool speed | 1.7 m/s |
| Power use at full load | 1.1 kW |
| Noise level | 59 dB |
| Protection rating | IP54 |
| Storage temperature | -21 to 51 C |

# Installation
Bolt the base to a concrete floor at least 200 millimetres thick. Tighten the base bolts to 100 newton metres in a cross pattern. The floor may slope by no more than 2 millimetres per metre.

Leave 20 centimetres free behind the controller cabinet for cooling air. The cable between arm and cabinet may be up to 33 metres long. Connect the mains supply last.

# First start
Release the emergency stop, switch on the cabinet and wait for the green light. Move each joint by hand guiding to its zero mark. Run the warm-up program for 35 minutes before the first production cycle, and for longer when the hall is below 10 degrees.

# Error codes
The pendant shows the code and stores it in the event log.

| Code | Meaning | What to do |
|---|---|---|
| E-2101 | Pendant not responding | Unplug the pendant for 10 seconds and plug it in again |
| E-2102 | Drive supply voltage too high | Measure the mains supply and fit the braking resistor |
| E-2103 | Joint 4 encoder signal lost | Reseat the encoder cable at the elbow connector |
| E-2104 | Gripper pressure too low | Check the air supply and replace the seal on the gripper valve |
| E-2105 | Network connection to cell lost | Check the switch port and restart the fieldbus module |
| E-2106 | Collision detected | Move the arm clear by hand guiding, then confirm on the pendant |
| E-2107 | Joint 2 motor over temperature | Let the arm cool for 30 minutes and clean the fan filter |
| E-2108 | Emergency stop circuit open | Release every stop button and press reset on the cabinet |
| E-2109 | Brake release failed | Do not move the arm; have the brake coil replaced |
| E-2110 | Payload higher than configured | Weigh the tool and part, then correct the load settings |
| E-2111 | Axis limit reached | Jog the joint back inside its range at low speed |
| E-2112 | Safety scanner lens dirty | Wipe the scanner window with a dry lint-free cloth |
| E-2113 | Program checksum mismatch | Restore the program from the last backup |
| E-2114 | Tool centre point not calibrated | Run the four-point calibration from the setup menu |
| E-2115 | Controller battery low | Replace the battery with the cabinet switched on |
| E-2116 | Lubricant level low | Refill the gearbox through the upper port |

# Maintenance
| Task | Interval in operating hours |
|---|---|
| Replace the cooling fan filter | 3,500 |
| Change the gearbox oil | 3,500 |
| Check the brake on every joint | 6,500 |
| Tighten the base bolts | 10,500 |
| Replace the controller battery | 6,000 |
| Inspect the cable harness | 8,500 |

Record every service in the log at the back of the cabinet door. Work on the brakes may only be done by Larkfield service staff.

# Spare parts
| Part | Order number |
|---|---|
| Gripper seal kit | 215-GSK-9628 |
| Cooling fan filter | 215-CFF-9052 |
| Encoder cable | 215-ENC-9732 |
| Controller battery | 215-BAT-5539 |
| Brake coil | 215-BRK-8552 |
| Teach pendant | 215-TPD-4895 |
| Gearbox oil, 1 litre | 215-OIL-4206 |
| Safety scanner window | 215-SSW-1980 |
| Wrist flange | 215-WFL-7740 |
| Main contactor | 215-MCT-8417 |

# Moving and disposal
Lift the arm only at the two marked eyes, with slings rated for 110 kg or more. Fold the arm into its transport position first. Return worn batteries and oil to depot G60.
