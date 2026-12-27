---
title: LR-420 Operator Manual
version: 1
effective: 2025-02-01
owner: Product
---
# Safety
Only trained operators may enter the robot cell. After switching off, wait at least 13 minutes before opening the controller cabinet, because the capacitors stay charged. In manual mode the arm moves no faster than 170 millimetres a second.

The safety fence must stand at least 2750 millimetres from the centre of the base. Never stand under a raised arm, even when it is paused.

# Technical data
| Property | Value |
|---|---|
| Maximum payload | 80 kg |
| Reach | 2400 mm |
| Weight without cabinet | 690 kg |
| Repeatability | 0.08 mm |
| Maximum tool speed | 1.9 m/s |
| Power use at full load | 8.0 kW |
| Noise level | 73 dB |
| Protection rating | IP67 |
| Storage temperature | -11 to 50 C |

# Installation
Bolt the base to a concrete floor at least 290 millimetres thick. Tighten the base bolts to 140 newton metres in a cross pattern. The floor may slope by no more than 3 millimetres per metre.

Leave 80 centimetres free behind the controller cabinet for cooling air. The cable between arm and cabinet may be up to 25 metres long. Connect the mains supply last.

# First start
Release the emergency stop, switch on the cabinet and wait for the green light. Move each joint by hand guiding to its zero mark. Run the warm-up program for 10 minutes before the first production cycle, and for longer when the hall is below 10 degrees.

# Error codes
The pendant shows the code and stores it in the event log.

| Code | Meaning | What to do |
|---|---|---|
| E-4101 | Collision detected | Move the arm clear by hand guiding, then confirm on the pendant |
| E-4102 | Payload higher than configured | Weigh the tool and part, then correct the load settings |
| E-4103 | Drive supply voltage too high | Measure the mains supply and fit the braking resistor |
| E-4104 | Gripper pressure too low | Check the air supply and replace the seal on the gripper valve |
| E-4105 | Joint 2 motor over temperature | Let the arm cool for 30 minutes and clean the fan filter |
| E-4106 | Lubricant level low | Refill the gearbox through the upper port |
| E-4107 | Safety scanner lens dirty | Wipe the scanner window with a dry lint-free cloth |
| E-4108 | Network connection to cell lost | Check the switch port and restart the fieldbus module |
| E-4109 | Emergency stop circuit open | Release every stop button and press reset on the cabinet |
| E-4110 | Controller battery low | Replace the battery with the cabinet switched on |
| E-4111 | Joint 4 encoder signal lost | Reseat the encoder cable at the elbow connector |
| E-4112 | Pendant not responding | Unplug the pendant for 10 seconds and plug it in again |
| E-4113 | Brake release failed | Do not move the arm; have the brake coil replaced |
| E-4114 | Program checksum mismatch | Restore the program from the last backup |
| E-4115 | Tool centre point not calibrated | Run the four-point calibration from the setup menu |
| E-4116 | Axis limit reached | Jog the joint back inside its range at low speed |

# Maintenance
| Task | Interval in operating hours |
|---|---|
| Replace the cooling fan filter | 11,500 |
| Change the gearbox oil | 5,000 |
| Check the brake on every joint | 9,500 |
| Tighten the base bolts | 2,000 |
| Replace the controller battery | 11,000 |
| Inspect the cable harness | 11,500 |

Record every service in the log at the back of the cabinet door. Work on the brakes may only be done by Larkfield service staff.

# Spare parts
| Part | Order number |
|---|---|
| Gripper seal kit | 420-GSK-1626 |
| Cooling fan filter | 420-CFF-7406 |
| Encoder cable | 420-ENC-6271 |
| Controller battery | 420-BAT-1887 |
| Brake coil | 420-BRK-3215 |
| Teach pendant | 420-TPD-7733 |
| Gearbox oil, 1 litre | 420-OIL-3745 |
| Safety scanner window | 420-SSW-1713 |
| Wrist flange | 420-WFL-3301 |
| Main contactor | 420-MCT-3982 |

# Moving and disposal
Lift the arm only at the two marked eyes, with slings rated for 1380 kg or more. Fold the arm into its transport position first. Return worn batteries and oil to depot A34.
