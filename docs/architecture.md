# Architecture

```
browser ──HTTP──> hub (laptop) ──HTTP──> rover daemon (Pi 5 / Jetson) ──> chassis
```

- **Rover daemon** owns the hardware. Each chassis implements `Drive` in `rover/drive.py`;
  only `SimulatedDrive` exists today.
- **Hub** serves the web interface and relays commands. `FootageStore` and `Detector` are
  interfaces without implementations yet.
- **Pipelines** run offline on stored footage.

Live video is planned over WebRTC. Candidate models include MobileNetV3 and small
vision-language models such as SmolVLM.

## Arm control

`rover/arm.py` moves every joint at 15° per second toward a target. Before each small step it checks
the arm against the rover, the ground and its own base. If commands stop for 0.5 s, the arm holds its
position, because cutting servo power could drop it. The servos report nothing back, so all angles
are commanded rather than measured, and the arm must be folded by hand before start-up.

## Communication-loss stop

The web interface repeats its drive command every 150 ms while a button is held. The daemon stops
the chassis when it has had no command for 500 ms. The check runs on the rover, so it works
when the network or the laptop fails. It cannot help if the daemon itself hangs, so real motor
drivers should also use a motor-controller timeout where the hardware has one.

## Design limits

- Speed: at most 5 mph (2.235 m/s); the software caps it at 2.2 m/s.
- Overall size: at most 24 × 36 × 16 in (61 × 91 × 41 cm).
