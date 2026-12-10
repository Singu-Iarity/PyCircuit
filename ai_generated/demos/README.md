# PyCircuit demos

> AI-generated (Claude). Real-world circuits that show off what PyCircuit can do. Run one with `python main.py` and type its path, for example `ai_generated/demos/tesla_coil.pycir`. Each `.png` next to a demo is the graph it makes.

| Demo | What it is | Shows off | Run time |
|---|---|---|---|
| [tesla_coil](tesla_coil.pycir) | A 10 kV spark-gap Tesla coil. The energy beats between two tuned tanks, the gap quenches, and the top load rings at ±160 kV | Coupled inductors (`K`), a `$t`-controlled spark gap, constants worked out from constants, energy as signal math | ~5 s |
| [power_supply](power_supply.pycir) | 120 V mains to regulated 5 V: center-tapped transformer, full-wave rectifier, zener + transistor regulator, with a load switched on partway through | A three-winding transformer, diodes, a zener, a BJT, a MOSFET switched by `PULSE`, the pass transistor's heat as a signal | ~1 s |
| [class_d_amp](class_d_amp.pycir) | A class-D audio amplifier: music compared with a triangle wave becomes PWM, a CMOS half-bridge switches ±12 V, and an LC filter gives back the music 12× bigger | A triangle made with `PULSE`, a comparator from `min`/`max`, a source that follows signals, NMOS + PMOS | ~15 s |
| [ring_oscillator](ring_oscillator.pycir) | A 5-stage CMOS ring oscillator whose clock speeds up from 1 to 4 MHz as its supply ramps | Subcircuits inside subcircuits, frequency measurement, an X-Y graph | ~4 s |
| [boost_converter](boost_converter.pycir) | A regulated 5 V → 12 V switch-mode converter with soft start, a feedback controller and a load step | A `PULSE` whose width follows a signal, a controller built from a signal-driven current source, anti-windup | ~35 s |

The run times are on one CPU core. The switching circuits (class-D, boost) take longest, because every switching edge is followed in detail.
