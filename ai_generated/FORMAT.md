# PyCircuit Input Format (`.pycir`)

> AI-generated reference (Claude). Describes the input file format for PyCircuit.
> Items marked **(planned)** are reserved syntax for later stages and don't need to be supported yet.

---

## 1. General rules

| Rule | Detail |
|---|---|
| One statement per line | Each line is a comment, a block header, a component, or a setting. |
| Blank lines | Ignored. |
| Whitespace | Strip every line (`line.strip()`) before processing. Spaces around commas don't matter. |
| Separator | Fields are separated by **commas**. Split with `line.split(",")`, then strip each field. |
| Case | Block names, setting names, and keywords (`DC`, `SIN`, `voltage`, `current`) are case-insensitive. Component names and node names are case-sensitive. **SI prefixes are case-sensitive** (see section 6). |

## 2. Line types

The first character of a stripped line determines its type:

| First character | Meaning | Example |
|---|---|---|
| `*` | Comment. The whole line is ignored. | `* this is a note` |
| `#` | Block header. Starts a new section. | `#circuit` |
| `@` | Setting (`@name: value`). Only valid in `#sim` and `#expect`. | `@time_step: 10us` |
| `$` | Variable (`$name = value`). Valid anywhere, even before the first block (section 6a). | `$R = 1k` |
| a letter | Component line. Only valid in `#circuit` and `#subcircuit`. | `R1, in, 1, 10` |

Comments go on their own line only. There are no comments at the end of a line.

## 3. Blocks

| Block | Required? | Contains |
|---|---|---|
| `#subcircuit <NAME>, <port>, ...` | no, can repeat | A reusable group of components (section 4a) |
| `#circuit` | yes | Component lines and subcircuit instances |
| `#sim` | yes | Simulation and output settings |
| `#expect` | no | The expected result, checked at the end of the run (section 8) |

- Block headers have **no colon**: `#circuit`, not `#circuit:`.
- Each block runs until the next block header or the end of the file. There is no end marker.
- Any non-comment line before the first block header is an error, except `$` variable lines.
- The usual order is `#subcircuit` blocks (if any), then `#circuit`, `#sim` and `#expect`. A subcircuit may also be defined after the `#circuit` block that uses it.

## 4. `#circuit`: components

```
<name>, <node+>, <node->, <value>
```

| Field | Meaning |
|---|---|
| `name` | Unique component name. **The first letter sets the type** (table below). Example: `R1`, `Rload`, `C2`. |
| `node+` | First node. For sources, this is the **positive** terminal. |
| `node-` | Second node. For sources, this is the **negative** terminal. |
| `value` | Component value (section 6). For sources, a source spec (section 5). |

### Component types

| Letter | Type | Value unit | Example |
|---|---|---|---|
| `R` | Resistor | ohms | `R1, in, 1, 10k` |
| `C` | Capacitor | farads | `C1, 1, 0, 4.7u` |
| `L` | Inductor | henries | `L1, 1, 2, 10m` |
| `V` | Voltage source | volts | `V1, in, 0, DC 10` |
| `I` | Current source | amps | `I1, 0, 1, DC 1m` |
| `D` | Diode (section 4b): `node+` is the anode, `node-` the cathode | a model | `D1, in, out, DIODE` |
| `M` | MOSFET (section 4c): **5 fields**, `name, drain, gate, source, model` | a model | `M1, out, in, 0, NMOS(2 1m)` |
| `Q` | BJT (section 4d): **5 fields**, `name, collector, base, emitter, model` | a model | `Q1, out, b, 0, NPN(200)` |
| `K` | Coupling between two inductors (section 4e): `name, inductor, inductor, k`. The two middle fields are **inductor names**, not nodes. | none (k is from -1 to 1) | `K1, L1, L2, 0.99` |
| `X` | Subcircuit instance (section 4a) | none | `X1, in, out, LOWPASS` |

- Any other first letter is an error.
- Resistors, capacitors and inductors need a value **greater than 0**. Sources may be 0 or negative.

### Nodes

- A node name is any text without commas: `in`, `out`, `1`, `n_mid`.
- **`0` is ground** (0 V reference). `gnd` is accepted as another name for `0`.
- Every circuit must use ground at least once.
- There is no separate node list. Nodes are collected from the component lines.
- Every part of the circuit needs a path back to ground. A group of parts connected to nothing else (for example `R2, x, y, 1k` on its own) can't be solved, and the program stops with a "can't be solved" message after loading.

### Current direction

For `current, X` outputs, positive current flows **into `node+`, through the component, and out of `node-`**.

Sources are the exceptions:

| Component | Positive current means | Example |
|---|---|---|
| `R`, `C`, `L` | Current flows into `node+`, through the component, and out of `node-` | `R1, a, b, 1k` with V(a) > V(b) reports a positive current |
| `V` | Current flows **out of the + terminal** into the circuit, so a source that is supplying power reports a positive current | `V1, in, 0, DC 10` driving a load reports a positive current |
| `I` | The source pulls current out of `node+` and **pushes it into `node-`** (the SPICE convention). The reported current is the source's own value. | `I1, 0, out, DC 1m` pushes 1 mA into `out` and reports `+1 mA` |
| `D` | Current flows from anode to cathode (forward), the same as `R` | a conducting diode reports a positive current |
| `M` | Current flows **into the drain and out of the source** | an NMOS that is on reports a positive current; a PMOS that is on reports a negative one |
| `Q` | The reported current is the **collector** current, flowing into the collector | an NPN that is on reports a positive current; a PNP that is on reports a negative one |
| `K` | A coupling has no current of its own; it always reports 0. Ask for the inductors' currents instead. | |

## 4b. Diodes (`D`)

```
D1, anode, cathode, DIODE              a typical small diode (like a 1N4148)
D2, a, k, DIODE(1n 1.8)                your own Is and n
DZ1, a, k, ZENER(5.1)                  also conducts backwards, 1 mA at 5.1 V reverse
DZ2, a, k, ZENER(5.1 1n 1.8)           Zener with your own Is and n
```

- **The model** is the Shockley diode equation: `I = Is * (e^(V / (n * VT)) - 1)`, where `V` is anode minus cathode and `VT = 25.865 mV` (room temperature).
  - **`Is`** (saturation current, default `2.52n`) sets where it turns on.
  - **`n`** (ideality factor, default `1.752`) sets how sharp the turn-on is.
  - The default diode drops about 0.65 V at a few mA.
- **`ZENER(bv)`** adds a backwards exponential, scaled so exactly 1 mA flows at `bv` volts reverse.
- **No signal variables** inside the brackets; constants and `{ }` math are fine.
- **How it is solved:** a diode makes the circuit nonlinear, so every step uses Newton (section 6b). At each pass the diode is replaced by its tangent line at the current guess: a resistor with the curve's slope, plus a current source. Repeating this converges on the exact diode answer. Past about e⁴⁰ the exponential carries on as a straight line, so a wild guess can't overflow. Each diode also has a 1 TΩ resistor across it, so a diode that is off never leaves a node cut off.
- With `@time_step: auto`, `@accuracy: 1e-4` is usually plenty for circuits with switching diodes, and much faster than the default.

## 4c. MOSFETs (`M`)

```
M1, drain, gate, source, NMOS              a typical small NMOS (threshold 2 V, K = 0.1 A/V²)
M2, d, g, s, NMOS(2 1m)                    threshold 2 V, K = 1 mA/V²
M3, d, g, s, NMOS(2 1m 0.02)               plus lambda = 0.02 /V
M4, d, g, s, PMOS(-2 1m)                   PMOS: threshold is negative, like on a datasheet
```

A MOSFET line has **5 fields**: name, drain, gate, source, model.

**The model** is the square law (SPICE level 1). With `vov = Vgs - threshold`:

| Region | When | Drain current |
|---|---|---|
| Off | `vov <= 0` | 0 |
| Triode (acts like a resistor) | `Vds < vov` | `K * (vov * Vds - Vds² / 2) * (1 + lambda * Vds)` |
| Saturation | `Vds >= vov` | `K / 2 * vov² * (1 + lambda * Vds)` |

- **`lambda`** (default 0) adds the small slope real transistors have in saturation. Give it a small value (like `0.01`) in circuits where two transistors fight, such as a CMOS inverter at its switching point; with 0, the output there isn't pinned to one value.
- **A PMOS** works the same with every voltage flipped.
- **Symmetric:** if the drain is below the source (above, for a PMOS), the two swap roles and the current flows backwards, as in a real MOSFET used as a switch.
- **The gate draws no current.** There is a 1 TΩ leak from gate to source and from drain to source, so a gate reached only through a capacitor, or a transistor that is off, never leaves a node cut off.
- **No signal variables** inside the brackets.
- **Solved with Newton** like the diode (section 4b), using three slopes (one each for the gate, drain and source voltages).

## 4d. BJTs (`Q`)

```
Q1, collector, base, emitter, NPN          a typical small transistor (beta 100, Is = 10 fA)
Q2, c, b, e, NPN(200)                      your own current gain (beta)
Q3, c, b, e, NPN(200 5f)                   beta and Is
Q4, c, b, e, NPN(200 5f 50)                plus an Early voltage of 50 V
Q5, c, b, e, PNP(100)                      a PNP
```

A BJT line has **5 fields**: name, collector, base, emitter, model. The settings are optional and fill in from the left.

**The model** is Ebers–Moll: two diode junctions (base–emitter and base–collector) back to back. With `VT = 25.865 mV`:

- `fwd = Is * (e^(Vbe / VT) - 1)` and `rev = Is * (e^(Vbc / VT) - 1)`
- Collector current: `Ic = (fwd - rev) * (1 - Vbc / VA) - rev / beta_r`
- Base current: `Ib = fwd / beta + rev / beta_r`
- The emitter carries both: `Ie = Ic + Ib`

`beta_r` (the reverse gain) is 1. Without an Early voltage, the `(1 - Vbc / VA)` part is left out.

| Region | When | What it does |
|---|---|---|
| Off | both junctions off | almost no current |
| Active | base–emitter on, base–collector off | `Ic ≈ beta * Ib`: an amplifier |
| Saturated | both junctions on | the collector sits about 0.1 V above the emitter: a closed switch |
| Reverse | base–collector on only | works backwards with a gain of `beta_r` (a transistor wired upside down) |

- **The Early voltage** `VA` (default: none) adds the small slope real transistors have in the active region: a bigger `Vce` lets a little more current through. It is the BJT's version of the MOSFET's `lambda`, and matters for amplifier gain.
- **A PNP** works the same with every voltage and current flipped.
- **Leaks:** each junction has a 1 TΩ resistor across it, so a transistor that is off never leaves a node cut off.
- **No signal variables** inside the brackets.
- **Solved with Newton** like the diode, using the slopes of the collector and base currents against all three node voltages.
- **No junction capacitance.** A real transistor has a few pF across each junction, which sets how fast it can switch. This model has none, so a circuit that flips by positive feedback (like a two-transistor astable oscillator) flips *instantly*, and `@time_step: auto` can't follow an instant jump (section 7c). Add small capacitors yourself, such as `Cbe1, b1, 0, 10p` and `Cbc1, b1, c1, 2p`; with them, a 47k / 10n astable ran at about 1.44 kHz.

## 4e. Coupled inductors and transformers (`K`)

```
L1, a, 0, 10m
L2, b, 0, 1m
K1, L1, L2, 0.99          L1 and L2 share their magnetic field, like the two windings of a transformer
```

A `K` line couples two inductors by name. Its value is the **coupling coefficient k**, which sets the mutual inductance `M = k * sqrt(L1 * L2)`: how much of each winding's field passes through the other.

- **k is between -1 and 1**, not including them. `0` means no coupling; `0.99` to `0.999` is a good transformer with a little leakage. A perfect transformer (`k = 1`) can't be solved, so use `0.999`.
- **The dots:** each inductor's first node is its dotted end. With a positive k, the dotted ends rise together; a negative k flips one winding.
- **Turns ratio:** for a transformer, the voltage ratio is about `sqrt(L2 / L1)`. So `10m` and `1m` step 10 V down to about 3.16 V, and `L2 = L1 / 100` gives a 10:1 transformer.
- **More windings:** couple each pair. A three-winding transformer needs `K12`, `K13` and `K23`. A set of k values that no real set of windings could have (for example three windings that are each strongly coupled, with one reversed against the other two) stops the program before the run, naming the `K` lines involved.
- **Inside subcircuits:** a `K` line inside a subcircuit couples that subcircuit's own inductors, so each copy (`X1`, `X2`) is a separate transformer.
- **Fixed values:** a coupled inductor's value can't follow a signal, and k can't either.
- **How it's solved:** each coupled inductor's current changes at a rate set by *every* winding's voltage (the inverse of the inductance matrix), so its row in the matrix reaches the other windings' nodes. A coupled inductor keeps track of its current directly (an inductor on its own tracks its flux), because in a tightly coupled transformer each current is a small difference of very large flux terms, which rounding would swamp.

## 4a. Subcircuits

A subcircuit is a group of components you define once and reuse.

```
#subcircuit LOWPASS, in, out
R1, in, mid, 1k
C1, mid, 0, 1u
R2, mid, out, 1k
C2, out, 0, 1u
#circuit
V1, src, 0, DC 10
X1, src, a, LOWPASS
X2, a, b, LOWPASS
```

- **Defining one:** `#subcircuit <NAME>, <port>, <port>, ...`. The ports are the subcircuit's connection points. The lines below the header are ordinary component lines, up to the next block header.
- **Using one:** in `#circuit` (or inside another subcircuit), write `X<name>, <node>, <node>, ..., <NAME>`. The nodes connect to the ports in order, so `X1, src, a, LOWPASS` connects `in` to `src` and `out` to `a`. The number of nodes must match the number of ports.
- **Ground is shared:** `0` / `gnd` inside a subcircuit is the circuit's ground. It can't be a port.
- **Names inside an instance** get the instance name in front: the parts of `X1` become `X1.R1`, `X1.C1` and so on, and its internal node `mid` becomes `X1.mid`. Use these names in `@output`, for example `@output: voltage, X1.mid` or `@output: current, X2.R2`.
- **Subcircuits inside subcircuits:** a subcircuit can use other subcircuits with `X` lines, as deep as you like, and in any order in the file. The names stack up: if `FULLADD` uses `X1, a, b, s, HALFADD` and `HALFADD` has an internal node `m`, then in `X7, ..., FULLADD` that node is `X7.X1.m` and the parts are `X7.X1.R1` and so on.
- A subcircuit can't end up inside itself, directly or through others (`A` uses `B` and `B` uses `A`), since that would never end. Each name can only be defined once.

## 5. Source specs (value field of `V` / `I`)

Voltage and current sources take the same specs. For a `V` source the values are volts; for an `I` source they are amps.

| Spec | Meaning | Example |
|---|---|---|
| `DC <v>` | Constant value | `DC 10` |
| `<v>` | Same as `DC <v>` | `10` |
| `SIN(<offset> <amplitude> <freq> [phase_deg])` | Sine wave: `offset + amplitude * sin(2*pi*freq*t + phase)` | `SIN(0 5 1k)` |
| `PULSE(<V1> <V2> <delay> <rise> <fall> <width> [period])` | Starts at `V1`, waits `delay`, ramps to `V2` over `rise`, stays there for `width`, ramps back over `fall`, and starts again every `period` (section 5a). With no period it pulses once. | `PULSE(0 5 0 1n 1n 0.5m 1m)` |
| `SWEEP(<min> <max> <f_min> <f_max>)` | Sine wave swinging between `min` and `max` whose frequency moves linearly from `f_min` to `f_max` over `sim_time`: `offset + amplitude * sin(2*pi*(f_min*t + (f_max - f_min)*t^2 / (2*sim_time)))`, where `offset = (max + min)/2` and `amplitude = (max - min)/2` | `SWEEP(0 5 100 10k)` |

Arguments inside `SIN(...)`, `PULSE(...)` and `SWEEP(...)` are separated by **spaces**, not commas, so splitting the line on commas doesn't break them apart. SI prefixes work inside the brackets: `SIN(0 5 1k)`.

- The keyword is case-insensitive: `sin(...)`, `Sweep(...)` and `dc 5` all work.
- `SIN` takes 3 or 4 arguments. A missing phase is 0.
- `SWEEP` takes exactly 4 arguments.
- The frequency of a `SWEEP` changes linearly, so the angle inside `sin` is the *integral* of the frequency. Using `sin(2*pi*f(t)*t)` instead would sweep to about `2*f_max - f_min`, not `f_max`.
- **How the angle is worked out:** the source keeps a running total of its angle, adding `2*pi * (f_prev + f_now)/2 * dt` each step (the average frequency over the step, times the step). For a fixed `SIN` frequency or a `SWEEP` this is exact, so it matches the formulas in the table. It also keeps the wave smooth when the frequency comes from a signal (section 6b).
- **Arguments can be expressions or signals:** `SIN(0 1 {1k + 1k * $Vc})`, `SIN(0 {0.5 + 0.5 * $Vm} 10k)`. Spaces inside `{ }` don't split the argument.
- Pick `@time_step` so there are at least 50-100 steps per cycle of the highest frequency, or the wave comes out jagged and too small. For 10 kHz that means `1us` or smaller. Or use `@time_step: auto` (section 7c), which picks the steps itself.
- **Adding a source type:** each spec lives in its own file in the `sources/` folder (`sin.py`, `pulse.py`, ...), loaded automatically. A file has a `NAME`, `check(args, i)` (checks and completes the bracket values), `value(comp, t, dt, sim_time)`, and optionally `repeats(comp)` (for `@sim_time: auto`) and `next_corner(comp, t)` (for `@time_step: auto`).

## 5a. Pulses (`PULSE`)

```
V1, clk, 0, PULSE(0 5 0 1n 1n 0.5m 1m)        a 1 kHz, 5 V square wave with 1 ns edges
V2, in, 0, PULSE(0 1 2m 10u 10u 1m)            one 1 ms pulse starting at 2 ms
V3, g, 0, PULSE(0 5 0 100n 100n {$d * 10u} 10u) a 100 kHz PWM whose width follows $d
```

The format is SPICE's: `V1` (the starting level), `V2` (the pulse level), `delay`, `rise`, `fall`, `width` and an optional `period`. One cycle goes: `V1` until `delay`, a straight ramp to `V2` over `rise`, `V2` for `width`, a straight ramp back to `V1` over `fall`, then `V1` until the next period starts.

- **Rise and fall must be greater than 0.** An instant jump can't be followed with `@time_step: auto` (section 7c), and `1n` or even `1p` acts the same as instant anyway.
- **The period** must be at least `rise + width + fall`. Leave it out for a single pulse. `@sim_time: auto` needs a period.
- **The duty cycle** of a square wave is about `width / period` (plus half the rise and fall).
- **With `@time_step: auto`** the steps land exactly on each corner of the pulse (where a ramp starts or ends). So a pulse much shorter than the run is never stepped over, and the edges are followed exactly however short they are: a 1 µs pulse in a 10 ms run, or 1 ps edges in a 1 s run, both work.
- **Signals** work in any argument, like the PWM above. They're only checked once worked out, so a width that grows past the period, for example, isn't caught.
- **Signals are read once per period:** a PULSE works out its signal arguments at the start of the run and at the start of each period, then keeps them for the whole period, the way a real PWM chip sets each cycle's width as the cycle begins. Its corners then stay put while a period is under way. (If the width followed a signal all the time, the corner where the pulse ends would move after every step, and the automatic steps would chase it, each one tinier than the last; a signal with ripple could even make the pulse end instantly.) Before the first period starts (during `delay`), the values from the start of the run are kept.
- **Adding a source type:** a source can say when its signal arguments are worked out with `args_due(comp, t)` (default: every step).

## 6. Numbers, prefixes, and units

A value is: **number**, then an optional **SI prefix**, then an optional **unit**.

```
10      10k     4.7u    4.7uF    10us    20ms    1meg
```

### SI prefixes (case-sensitive)

| Prefix | Multiplier | Prefix | Multiplier |
|---|---|---|---|
| `T` | 1e12 | `m` | 1e-3 |
| `G` | 1e9 | `u` | 1e-6 |
| `M` or `meg` | 1e6 | `n` | 1e-9 |
| `k` | 1e3 | `p` | 1e-12 |
| | | `f` | 1e-15 |

`m` is milli and `M` is mega.

### Units (optional, not checked against the component type)

`V`, `A`, `ohm`, `F`, `H`, `s`, `Hz` (case-insensitive)

Parsing order: if the whole value is a plain number (including e-notation like `1e-5`), use it directly. Otherwise read the number, then check for `meg` before single-letter prefixes, then treat anything left over as the unit. If the leftover text isn't in the list above, it's an error.

`%` is not a unit here. It's only allowed in `@tolerance`, which checks for it separately.

Watch out for `1f`: it means 1 femto, **not** 1 farad. Write farads as `1F` or `1`.

## 6a. Variables and expressions

A `$` line defines a variable: `$name = value`, or just `$name value`. A name starts with a letter or `_`, followed by letters, digits or `_`. Variables are **used** with the `$` too: `R1, a, b, $R`.

There are two kinds, and the program tells them apart by what's on the right side:

| Kind | Right side | Worked out | Example |
|---|---|---|---|
| **Constant** | A number or math on constants | Once, while loading | `$R = 1k`, `$C = 1/(2*pi*$R*$fc)` |
| **Signal** | Starts with `voltage` or `current` (an output form, section 7), or uses another signal | Again at every time step | `$V = voltage, out`, `$P = {$V * $I}` |

**Rules**

- **Define before you use.** The file is read top to bottom, so a variable must be defined on a line above where it is used. Variables are global: one set for the whole file, including subcircuits.
- **Redefining** a name replaces it from that line down.
- **Math outside a `$` line goes in braces**, wherever a value goes: `R2, b, 0, {2*$R}`, `@sim_time: {20/$fc}`, `V1, in, 0, SIN(0 1 {2*$f})`. A bare `2*$R` is an error. On a `$` line the braces are optional: `$C = 1/(2*pi*$R*$fc)`.
- **Inside expressions:** `+ - * / ^` (`^` is a power; `**` is an error), brackets, numbers with SI prefixes and units (`{2*4.7k}`), and `pi`, `e`, `sqrt`, `exp`, `log` (natural), `log10`, `sin`, `cos`, `tan`, `abs`, `min`, `max` (`min` and `max` take two or more values).
  - **Order:** brackets, then `^` (right to left, so `2^3^2` is `2^9`), then a leading minus (`-2^2` is `-4`), then `* /`, then `+ -`, then one comparison.
  - **Comparisons** `<`, `>`, `<=`, `>=`, `==`, `!=` give 1 if true and 0 if false: `{5 * ($V > 2.5)}` is 5 V when `$V` is above 2.5 V and 0 otherwise. A comparison is an instant jump, so see section 7c before using one with `@time_step: auto`.
  - **Checked while loading:** an unknown name, a function with the wrong number of values, or a missing bracket stops the program with a message before the run starts.
  - **Adding functions:** the functions and constants come from the `functions/` folder. Any `.py` file there with a `FUNCTIONS` dict (`name: (function, fewest values, most values or None)`) or a `CONSTANTS` dict (`name: number`) is loaded automatically, so a new function is one line.
- **Constants work anywhere a value goes:** component values, source specs, settings, `@value`, `@at` and so on.
- **Signals** can only be used where a changing value makes sense:
  - **Component values** (section 6b): `Rtop, in, out, {100 + 1k * $Vo}`.
  - **`@output`, `@y_axis`, `@x_axis` and `@check`**, written as just the name: `@output: $P`, `@check: $P`, `@output: frequency, $P`. The label is the name (`$P`), with no unit, because the program can't know what unit V × A should have. Use `@ylabel` to add one.
  - **Inside `SIN(...)`, `PULSE(...)` and `SWEEP(...)`**, as any argument: `SIN(0 1 {1k + 1k * $Vc})` (section 6b).
  - Anywhere else (`@time_step`, `@value`, `@at`) is an error.
- **`$t` is built in:** it is the time in seconds, a signal that is always defined. `$Vm = sin(2 * pi * 200 * $t)` is a 200 Hz sine with no extra source; `R1, a, b, {1k + 500 * sin(2 * pi * 50 * $t)}` is a resistor that wobbles over time; `@output: $t` gives the time itself. Defining your own `$t` is an error.
- `$name = frequency, ...` isn't supported yet. Use `@output: frequency, ...` instead.

**How signals are worked out:** each time step, after the circuit is solved, the signals are worked out in the order they were defined, so a signal can use any signal above it. Before the first step they get their values at t = 0.

## 6b. Components with signal values

A component's value can follow a signal, which allows things like voltage-controlled resistors and feedback circuits:

```
$Vo = voltage, out
#circuit
V1, in, 0, DC 10
Rtop, in, out, {100 + 1k * $Vo}
Rbot, out, 0, 1k
C1, out, 0, 1u
```

- **Which components:** R, C and L values, DC `V` / `I` sources (`V2, a, 0, {2 * $Vin}` or `DC {2 * $Vin}`), and any argument of `SIN(...)` / `SWEEP(...)` (`Vosc, out, 0, SIN(0 1 {1k + 1k * $Vc})`, a voltage-controlled oscillator).
- **Solved together with the circuit:** each step, the values and the circuit are solved *at the same time* (Newton-Raphson), so the value and the signals it reads always agree. The circuit above without `C1` gives exactly 2.659751 V from the very first step. Strong feedback (gain of 100 000 or more) works too.
- **How it works:** the program guesses the answer (the previous step's, or with `@time_step: auto` where the last three steps are heading), works out the `$` values from that guess, measures how far off the circuit equations are, then corrects the guess. This repeats until the correction is below about one part in a billion, which normally takes 2 to 5 passes. If a correction would make a value invalid (like a resistor going below 0), it takes half the correction instead.
- **How the corrections are found:** every component already knows how its own current changes with the voltages it's connected to. What's left is the path through the signals: a voltage changes a signal, which changes a `$` value. For that part, each voltage a signal reads is nudged a tiny amount, and only the components whose values follow signals are worked out again, so circuits with a lot of feedback stay fast.
- **Step splitting:** if a step still won't settle after 50 passes, it is tried as two half steps, then quarter steps and so on, down to 1/1024 of `@time_step`. If even that fails, the run stops early (below).
- **Only when needed:** circuits with no `$` component values skip all of this and solve exactly as before, with the same speed and numbers.
- **First guess is all zeros:** at t = 0 the first guess sets every signal to 0, so an expression must be valid there. `{1 / $V}` fails at the start; `{1 / (1m + abs($V))}` works.
- **Runaway detector:** after each step, if any node voltage, source current or signal is `nan`, infinite, or bigger than `@max_value` (default `1e9`), the run stops early. So does a step that can't be solved even when split. When a run stops early:
  - It prints `Warning: the simulation stopped at <time>: <reason>. The results below are up to that point.`
  - Results, plots and the CSV cover everything up to the step before it stopped.
  - The `#expect` checks are skipped (and `run_tests.py` reports `ERROR`).
- **Changing C and L are handled correctly:** capacitors track their charge (q = C·v) and inductors their flux (φ = L·i), so a changing value moves charge the way a real one would.
- **Must stay above 0:** if an R, C or L value works out to 0 or less (or to `nan`), the run stops with a message such as `at 1 us, R2's value became -500, but it has to stay above 0`. An expression that can't be worked out (like dividing by zero) stops the run the same way.

## 7. `#sim`: settings

Format: `@<name>: <value>`. Split on the **first** colon only (`line.split(":", 1)`). A setting written without a colon (`@time_step = 1us`) is an error.

| Setting | Required? | Value | Example |
|---|---|---|---|
| `@time_step` | yes | Time value (section 6), or `auto` to let the program choose (section 7c) | `@time_step: 10us` |
| `@sim_time` | yes | Time value, at least as long as `time_step` (which must be greater than 0), or `auto` to run until the circuit settles (section 7d) | `@sim_time: 20ms` |
| `@output_type` | yes | `value`, `plot`, or `both` | `@output_type: value` |
| `@accuracy` | no | Only with `@time_step: auto`: the error each step may add, as a fraction of that value's size (section 7c). Default `1e-6` | `@accuracy: 1e-4` |
| `@max_step` | no | Only with `@time_step: auto`: the longest step allowed. Default `@sim_time / 100` (with `@sim_time: auto`, see section 7d) | `@max_step: 10us` |
| `@max_value` | no | The runaway limit (section 6b): the run stops early if any voltage, current or signal grows past this. Default `1e9` | `@max_value: 1k` |
| `@output` (or `@y_axis`) | yes, can repeat | What to measure (below). `@y_axis` is another name for `@output` and works exactly the same; it can read better next to `@x_axis` on an X-Y graph. | `@output: current, R1` |
| `@output_folder` | no | The folder the graph and results file are saved in (section 7e). Default: the folder you run `main.py` from | `@output_folder: results` |
| `@plot_file` | no | Name of the graph file. `.png` is added if there's no extension. Default: `<input name>.png` | `@plot_file: rc_graph` |
| `@results_file` | no | Name of the results file, or `none` to not write one. Default: `<input name>_results.csv` | `@results_file: rc_data.csv` |
| `@show_plot` | no | `yes` or `no`: whether the graph window opens. With `no`, the graph is still saved. Default `yes` | `@show_plot: no` |

Plot settings are in section 7a. Where files are saved is in section 7e.

### `@output` forms

| Form | Meaning |
|---|---|
| `voltage, <node>` | Voltage at `node` relative to ground |
| `voltage, <node_a>, <node_b>` | `V(node_a) - V(node_b)` |
| `current, <component>` | Current through a component (direction in section 4) |
| `frequency, <form>` | Frequency in Hz of any form above, e.g. `frequency, voltage, out` or `frequency, current, L1` (section 7b) |
| `$<name>` | A signal variable, e.g. `$P` (section 6a) |

- The node or component an `@output` names must exist in the circuit. `gnd` works as a node name here too.
- With `output_type: value`, the program reports the result at the **final** time step.
- With `plot`, it plots the result over the whole simulation.
- Every output is also written to `<input name>_results.csv`, with one row per time step (section 7e).

## 7a. Plot settings (`#sim`)

These only change the graph. They go in the `#sim` block, mixed in with the `@output` lines, and **their order matters**.

| Setting | Applies to | Value | Example |
|---|---|---|---|
| `@plot` | Starts a new graph | Title of the graph | `@plot: RLC voltages` |
| `@x_axis` | The current `@plot` | An output form (section 7), used instead of time on the x-axis | `@x_axis: current, L1` |
| `@ylabel` | The current `@plot` | Y-axis label text | `@ylabel: Voltage (V)` |
| `@ylim` | The current `@plot` | `<min>, <max>`, smallest first | `@ylim: -3, 3` |
| `@xlim` | Every graph that plots against time | `<min>, <max>`, smallest first | `@xlim: 5ms, 15ms` |
| `@color` | The `@output` just above it | Any colour matplotlib accepts | `@color: tab:orange` |

How the outputs are grouped into graphs:

- Everything below about `@output` applies to `@y_axis` too, since it's the same setting.
- An `@output` **before any `@plot`** gets a graph of its own, as in older files.
- A `@plot` line starts a new graph. Every `@output` after it is drawn on that graph until the next `@plot`. Each line gets its own colour, and a legend is added when there is more than one line.
- A graph with one line uses that output as its y-axis label, for example `V(out) [V]`. A graph with several lines has no y-axis label unless you give `@ylabel`.
- Graphs that plot against time share one time axis, so `@xlim` is a single setting for all of them.
- `@x_axis` makes the graph an X-Y plot, for example voltage against current. The x-axis quantity is recorded as an extra output, so it also shows up in the printed summary and the results CSV. `@xlim` does not apply to X-Y graphs; they always show the whole run.
- `@ylabel`, `@ylim` and `@x_axis` must come after a `@plot` line, and `@color` must come after an `@output` line. Otherwise loading the file fails with an error.
- `@color` accepts names (`red`), matplotlib's palette (`tab:blue`), hex (`#e07020`) and greys from `0` (black) to `1` (white). An `@output` without `@color` gets matplotlib's next automatic colour.
- Range values take SI prefixes: `@ylim: -5m, 5m`.

Example:

```
@output_type: plot
@xlim: 7ms, 11ms
@plot: Input vs capacitor voltage
@ylabel: Voltage (V)
@output: voltage, in
@color: black
@output: voltage, 2
@color: tab:orange
@plot: Capacitor voltage vs current
@x_axis: current, L1
@y_axis: voltage, 2
```

The last graph uses `@y_axis` instead of `@output`; either works.

## 7b. Frequency outputs

`frequency, <form>` measures how fast a voltage or current repeats. It works anywhere an output form does: `@output`, `@y_axis`, `@x_axis` and `@check`. Its label is like `f(V(out)) [Hz]`.

How it is measured (in `frequency.py`, after the simulation finishes, since one time step alone can't show a frequency):

- The signal's **average over the whole run** (weighted by time, so uneven steps don't tilt it) is its middle level. A new cycle starts each time the signal rises up through that level. The crossing time is found to a fraction of a time step by drawing a straight line between the two steps on either side.
- One **period** is the time between two rising crossings in a row, and the frequency is `1 / period`.
- **Hysteresis:** after a crossing, the signal has to drop more than 2% of its full swing (max − min) below the middle before the next crossing counts, so small wobbles at the middle level aren't counted as cycles.

What the values look like:

- Each time step shows the frequency of the **most recent complete cycle**, so a plot is a staircase that changes once per cycle. For a `SWEEP` it lags about one cycle behind the source.
- It is **0** until the first full cycle has finished, and stays 0 for a signal that doesn't swing (DC).
- `@value` can use `Hz` and SI prefixes: `@value: 5.03kHz`.
- **Limitation:** a signal that dies away toward a level other than its average reads a little off near the end, because its crossings are measured at the wrong level. For example, the ringing current in `tests/frequency_test.pycir` settles at 0 A but averages 0.2 mA, and reads 5003 Hz instead of 5030 Hz. Measuring a voltage that settles near its average (like the capacitor's) avoids this.

## 7c. Automatic time steps (`@time_step: auto`)

With `@time_step: auto`, the program chooses each step's length as it goes: short where things change quickly (a fast start, a sharp edge, a high frequency), long where they change slowly.

```
@time_step: auto
@accuracy: 1e-6       optional, this is the default
@max_step: 10us       optional, default @sim_time / 100
@sim_time: 20ms
```

**How it decides:** after solving each step, it also *guesses* the new values by extending a parabola through the last three points. The solver and the parabola are wrong in opposite directions by known amounts, so how far apart they land shows how wrong the step is (`error_ratio` in `solver.py`). If the error is more than `@accuracy` times the biggest size that value has reached, the step is thrown away and tried again shorter. Nothing is saved until a step is accepted, so a rejected step leaves no trace. After a good step, the next one can be up to twice as long.

- **It starts tiny** (a billionth of `@sim_time`; with `@sim_time: auto`, of one cycle, or of 1 ms if nothing repeats) and grows quickly, so a circuit that moves much faster than you'd expect at t = 0 is still followed correctly. With a fixed step, a time constant much shorter than `@time_step` gives a wrong start.
- **It lands exactly on every `@at` time** in `#expect`, and on `@sim_time`, so checks are exact.
- **`@accuracy`** is per step, so the error over a whole run is bigger, especially for something that rings for many cycles. Measured against exact answers, the default `1e-6` stayed within 0.1% overall. `1e-4` is about 4× faster but was 2% off on a ringing RLC by the end. Smaller is more accurate and slower.
- **Small wiggles on top of a big value** get accuracy relative to the big value. If the detail matters, lower `@accuracy`.
- **`@max_step`** sets the longest step. Lower it for a smoother plot of something slow; raise it for a long, quiet run.
- **Newton starts from the prediction:** for circuits solved with Newton (section 6b), each step's first guess is where the parabola says the values are heading, which saves passes. Right after a sudden change the prediction can be a poor start, so if Newton fails from it, it tries once more from the previous step's values.
- **At a source's corner** (section 5a), the points before the corner would mislead the parabola, so it starts again from the corner, with a step a tenth of the one that landed there.
- **Linear circuits use a ladder of step sizes:** in a circuit with no diodes, transistors or `$` component values, each step is rounded down to one of 8 sizes per doubling (each about 9% longer than the last). The same few sizes come up again and again, and the solver keeps the factorised matrix (the slow part of solving, done once per step size) for the last 4 sizes used, so it rarely has to factorise again. Rounding down only makes a step shorter, so accuracy is never worse. It takes about 4% more steps, but on the 243-node transmission-line test it factorised 88 times instead of 3631.
- **If Newton fails** on a step, the step is tried again a quarter as long. If steps would have to shrink below a millionth of a billionth of `@sim_time`, the run stops early (section 6b), keeping the results so far.
- The results file and plots use the real (uneven) times, and frequency outputs work the same way.
- **An instant jump can't be crossed.** A value that jumps with no time in between, such as `{5 * (sin(2 * pi * 1k * $t) > 0)}` (a square wave made from `$t`), has the same big error however short the step that crosses it, so the steps shrink until the run stops. Give the edge a little time instead (`{5 * min(1, max(0, ($t - 1m) / 10u))}` rises from 0 to 5 V over 10 µs starting at 1 ms), or use a fixed `@time_step`. For square waves and clocks, `PULSE` (section 5a) does this for you.

## 7d. Automatic run length (`@sim_time: auto`)

With `@sim_time: auto`, the run carries on until every voltage and current has stopped changing, then stops by itself.

```
@time_step: auto      a fixed step works too, but auto is much faster for this
@sim_time: auto
```

**How it decides** (`settled` in `solver.py`):

- **DC circuits** (no SIN sources): it watches windows of time that each run from `t0` to `1.5 * t0`, so they get longer as the run goes on. In each window it notes the highest and lowest each value reached. A window is *quiet* if every value moved by less than `1e-4` (`SETTLE`) of the biggest size it has reached. **Two quiet windows in a row** and the run stops. Because the windows grow, a slow drift still shows up over a long window even when each step barely changes anything.
- **Circuits driven by SIN sources** never stop moving, so it looks at each value **once per cycle**, at the same point in the cycle, and applies the same window rule to those samples. The run always stops on a whole cycle. With several SINs, a "cycle" is the time until they all line up again: 1 kHz and 1.5 kHz line up every 2 ms.
- **It carries on until the latest `@at`**, if that is later than when the circuit settled.
- **It gives up after 200,000 steps** (`MAX_SETTLE_STEPS`): the run stops early, keeping the results so far, with a message to set `@sim_time` yourself. This is what happens with a circuit that oscillates by itself.
- **With `@time_step: auto`**, steps are at most a 20th of a cycle for SIN circuits (so each cycle is drawn smoothly), or at most a tenth of the time so far for DC circuits. `@max_step` overrides either.

**It can't be used with** (an error, asking you to set `@sim_time` yourself):

- A `SWEEP` source, which by design never settles
- `$t`, in a signal or a component value
- Signals inside a `SIN(...)` (its frequency could change while it runs)
- SIN frequencies that don't line up again within 100 cycles of the slowest one (like 1 kHz and 1.0001 kHz)

**Known limitation:** a circuit that would oscillate but is perfectly balanced at the start can look settled. A ring oscillator made of identical inverters starts with every node at exactly half the supply and nothing to tip it, so the simulation sits there (a real one starts from noise). Give it a small push, such as a slightly different capacitor, or set `@sim_time` yourself.

## 7e. Where results are saved

```
@output_folder: results       the graph and results file go in a "results" folder next to the .pycir file
@plot_file: rc_graph          saved as rc_graph.png
@results_file: none           no results file
@show_plot: no                save the graph without opening its window
```

- **`@output_folder`:** a relative path is read from the folder the `.pycir` file is in, not from where you run the program, so a circuit file and its results stay together however you start it. A full path (`C:\Users\me\sims`) works too. The folder is made if it doesn't exist. For a circuit typed in by hand, a relative path is read from where you run the program.
- **Without `@output_folder`** the files go where they always have: the folder you run `main.py` from.
- **`@plot_file` / `@results_file`** set the file names inside that folder. With no extension, `.png` or `.csv` is added.
- After the run, the program prints where each file was saved.
- Paths can contain spaces and colons; everything after the first colon of the line is the path.

## 8. `#expect`: test results (optional)

The block holds one or more **checks**. Each `@check` line starts a new check, and the `@at`, `@value` and `@tolerance` lines below it belong to that check, up to the next `@check`.

| Setting | Required? | Value | Example |
|---|---|---|---|
| `@check` | no (see "old style" below) | What to check, in the same form as `@output` (section 7): the type, then the node(s) or component | `@check: current, X2.R2` |
| `@at` | no (default: the final time step) | The time to check at. It must be between `@time_step` and `@sim_time` (with `@time_step: auto`, after 0); the nearest time step is used. With `auto`, a step lands exactly on it. | `@at: 1ms` |
| `@value` | yes, in every check | The expected result, in base units | `@value: 0.71429m` |
| `@tolerance` | no (default `1%`) | Allowed error, relative (`1%`) or absolute (`1m`). Can't be negative. Applies to this check only. | `@tolerance: 0.1%` |

```
#expect
@check: voltage, out
@at: 1ms
@value: 3.1606
@tolerance: 0.1%
@check: voltage, out
@at: 2ms
@value: 4.3233
@check: current, C1
@at: 1ms
@value: 1.8394m
@check: voltage, in, out
@value: 0.25
```

- A check **passes** when `abs(computed - value) <= tolerance`. For a relative tolerance, the allowed error is `tolerance * abs(value)`.
- **Several times:** to check one quantity at several times, repeat the `@check` with a different `@at` each time.
- **Each check has its own tolerance.** Every check starts at the default 1%, so a `@tolerance` never carries over to the next check.
- **Anything can be checked, not just `@output`s.** If what a `@check` names isn't already an `@output`, it is recorded as an extra output, so it also shows up in the printed summary and the results CSV.
- **Old style:** `@value` / `@tolerance` with no `@check` before them check the **first** `@output` at the final time step, as older files do.
- Any other setting in `#expect` (a typo like `@vlaue`) is an error.

Where the results show up:

- **Normal run (`main.py`):** after the summary, before any plot window opens, it prints one line per check, such as `PASS: V(out) [V] at 1 ms expected 3.1606 (1%), got 3.15968`, or `FAIL: ... off by 0.001`.
- **Test runner (`ai_generated/run_tests.py`):** runs every `.pycir` file in `tests/` and prints PASS, FAIL, SKIP (no `#expect` block) or ERROR for each. A file with one check gets a single line. A file with several checks shows `3/4 checks passed`, with each check on its own line below; the file passes only if every check does. Both use the same comparison function, `check_expect` in `output.py`.

### Loose tolerance warning

This is checked separately for each check. If a tolerance is more than **25% of its `@value`**, the program assumes it may be a typo, such as `@tolerance: 10` (an absolute ±10) written instead of `10%`.

- `main.py` prints a warning for each loose tolerance, then asks once: `Is this the tolerance you meant? (y/n)`. Anything other than `y` / `yes` stops the program before the simulation runs.
- The test runner doesn't stop. It adds the warning to the end of that check's result line.
- An absolute tolerance is compared as a percentage of `@value`, so `@tolerance: 0.1` with `@value: 6` (about 1.7%) gives no warning. With `@value: 0` there is nothing to compare against, so no warning is given.

## 9. Errors

All of these stop the program with a message instead of a crash. Errors about a single line include its **line number**.

**Checked line by line:**

- A line outside any block
- A component line that doesn't have exactly 4 fields (5 for a MOSFET or BJT)
- An unknown component type letter
- A `K` line naming a component that doesn't exist, isn't an inductor, or has a signal value; coupling an inductor with itself or the same pair twice; a k that isn't between -1 and 1; or couplings that can't all be true at once
- An unknown diode, MOSFET or BJT model, the wrong number of settings in its brackets, a signal variable inside them, a Zener breakdown of 0 or less, a MOSFET `K` of 0 or less or a negative `lambda`, or a BJT beta, `Is` or Early voltage of 0 or less
- A resistor, capacitor or inductor with a value of 0 or less
- A value that can't be parsed (bad number, prefix, or unit)
- A source spec with a missing `)`, an unknown keyword (like `PULSE(...)`), or the wrong number of arguments
- `@ylabel`, `@ylim` or `@x_axis` before any `@plot`, or `@color` before any `@output`
- A range (`@xlim`, `@ylim`) that doesn't have exactly two values, smallest first
- An unknown `@color`
- A bad `#subcircuit` header (no name, no ports, defined twice, or ground used as a port), or a subcircuit that ends up inside itself
- An unknown setting in `#expect`
- A bad `$` line, a variable used before it is defined, or an expression that can't be read or worked out
- A signal variable used somewhere other than a component value (including inside `SIN(...)` / `SWEEP(...)`), `@output`, `@y_axis`, `@x_axis` or `@check`
- A setting line (starting with `@`) with no colon

**Checked once the whole input is in:**

- No components
- A missing `@time_step`, `@sim_time` or `@output_type`, or no `@output` lines
- `@output_type` that isn't `plot`, `value` or `both`
- `@time_step` of 0 or less, or `@sim_time` shorter than `@time_step`
- `@accuracy` not between 0 and 1, or `@max_step` of 0 or less, or `@max_step` without `@time_step: auto`
- `@show_plot` that isn't `yes` or `no`
- A `$t = ...` line (`$t` is the built-in time)
- Duplicate component names (including the `X1.R1`-style names inside subcircuits)
- No ground node (`0` / `gnd`) in the circuit
- An `@output` or `@check` with the wrong form, or one that names a node or component that doesn't exist
- An `X` line that names an unknown subcircuit, or connects the wrong number of nodes
- A check with no `@value`, a negative `@tolerance`, or an `@at` outside `@time_step`...`@sim_time`
- `@sim_time: auto` with a SWEEP, `$t`, signals inside a SIN, or SIN frequencies that don't line up within 100 cycles (section 7d)

**Found while solving:**

- A circuit that can't be solved (a "singular matrix"), usually because part of it has no path to ground, a node is fed only by current sources, or a loop is made only of voltage sources
- A component value from a signal that goes to 0 or below, or a signal or component expression that can't be worked out (section 6b). Newton first tries smaller corrections and split steps; only if those fail does the run stop early, keeping the results so far
- Feedback that can't be solved at t = 0 (an error, since there are no results yet)
- A value growing past `@max_value`, or becoming `nan` or infinite (the run stops early, section 6b)
- With `@sim_time: auto`, a circuit that hasn't settled after 200,000 steps (the run stops early, section 7d)

Unknown `@` settings are stored and ignored, not reported.

## 9a. Running a circuit

- **From the command line:** `python main.py tests/RC_test.pycir` runs that file straight away, without asking for a path. `python main.py test` runs the test runner.
- **Progress:** a run that takes longer than a second shows how far it has got, on one line that updates in place: `simulating [#############-----------------]  44.8%  (t = 897 us)`. With `@sim_time: auto` there's no end to measure against, so it shows just the time. The line is cleared when the run ends.

### Typing a circuit in by hand

`main.py` without a file asks for a file path. If what you type isn't a file it can open, it treats it as the first line of a circuit and asks for the rest one line at a time:

```
please enter your first line of data or path to file: #circuit
Line 2: V1, a, 0, 5
Line 3: R1 a, 0, 1k
  Line 3: 'R1 a, 0, 1k' should have 4 fields: name, node+, node-, value
  That line was not added, please type it again.
Line 3: R1, a, 0, 1k
...
Line 8:
  The circuit isn't complete yet: missing the @time_step setting in the #sim block
  Add the missing lines, then submit an empty line again.
Line 8: @time_step: 1us
Line 9:
Program compiled successfully, beginning computation...
```

- Each line is checked as soon as it's entered, together with the lines before it. A bad line is not added, and the same line number is asked for again.
- An **empty line** means "done". The whole-circuit checks from section 9 run then. If one fails, you can keep adding lines and submit an empty line again.
- Type **`quit`** to stop without running anything.
- Outputs from a hand-typed circuit are saved as `manual.png` and `manual_results.csv`.

## 10. Examples

### DC voltage divider (`tests/test_case.pycir`)

```
* Project Proposal Test Case
* name, node+, node-, value   (type from first letter; node 0 = ground)
#circuit
V1, in, 0, DC 10
R1, in, 1, 10
R2, 1, 0, 90
#sim
@time_step: 10us
@sim_time: 20ms
@output_type: value
@output: current, R1
#expect
@value: 0.1
@tolerance: 1%
```

Check: I = 10 V / (10 + 90) ohm = 0.1 A.

### RC charging (tests the time stepping)

```
* RC charging: tau = R*C = 1k * 1u = 1ms
#circuit
V1, in, 0, DC 5
R1, in, out, 1k
C1, out, 0, 1u
#sim
@time_step: 1us
@sim_time: 1ms
@output_type: value
@output: voltage, out
#expect
@value: 3.1606
@tolerance: 1%
```

Check: V(t) = 5 * (1 - e^(-t/RC)) = 5 * (1 - e^-1) ≈ 3.1606 V at t = 1 ms.

### Current source (`tests/current_and_voltage_source_test.pycir`)

```
#circuit
V1, in, 0, DC 10
R1, in, a, 1k
I1, 0, a, 2m
R2, a, 0, 1k
#sim
@time_step: 10us
@sim_time: 1ms
@output_type: value
@output: voltage, a
#expect
@value: 6
@tolerance: 0.1%
```

Check: at node a, (10 - Va)/1k + 2 mA = Va/1k, so Va = 6 V.

### Subcircuits (`tests/subcircuit_test.pycir`)

The `LOWPASS` block from section 4a, used twice in a row into a 10 kΩ load. It has outputs inside the instances, and an `#expect` block with several checks, one of them on a component (`Rload`) that isn't an `@output`:

```
@output: voltage, b
@output: voltage, X1.mid
@output: current, X2.R2
#expect
@check: voltage, b
@value: 7.1429
@tolerance: 0.1%
@check: voltage, X1.mid
@value: 9.2857
@tolerance: 0.1%
@check: current, X2.R2
@value: 0.71429m
@tolerance: 0.1%
@check: current, Rload
@value: 0.71429m
@tolerance: 0.1%
```

Check: at DC the capacitors carry no current, so the chain is 4 × 1 kΩ in series with 10 kΩ. The current is I = 10 / 14k ≈ 0.71429 mA through every resistor, V(b) = 10k × I ≈ 7.1429 V, and V(X1.mid) = 10 − 1k × I ≈ 9.2857 V.

### Frequency (`tests/frequency_test.pycir`)

```
#circuit
V1, in, 0, SIN(2 1 1k)
R1, in, out, 1k
C1, out, 0, 0.1u
V2, step, 0, DC 1
R2, step, a, 2
L1, a, ring, 1m
C2, ring, 0, 1u
#sim
@time_step: 1us
@sim_time: 5ms
@output_type: value
@output: frequency, voltage, out
@output: frequency, voltage, ring
#expect
@check: frequency, voltage, out
@value: 1kHz
@tolerance: 0.1%
@check: frequency, voltage, ring
@value: 5.030kHz
@tolerance: 0.1%
```

Check: a filter changes a sine's size and timing but not its frequency, so `out` stays at 1 kHz. The RLC circuit rings at f0 = 1/(2π√(LC)) ≈ 5.033 kHz, nudged down by its resistance to f0·√(1 − 1/(4Q²)) ≈ 5.030 kHz, with Q = √(L/C)/R ≈ 15.8.

### Variables (`tests/variables_test.pycir`)

An RC low-pass filter designed from its cutoff frequency, so changing `$fc` re-tunes the capacitor, the time step and the run length together:

```
$R = 1k
$fc 1.5kHz
$C = 1/(2*pi*$R*$fc)
$dt = {1/($fc*200)}
#circuit
V1, in, 0, SIN(0 1 $fc)
R1, in, out, $R
C1, out, 0, $C
R2, out, 0, {100*$R}
#sim
@time_step: $dt
@sim_time: {20/$fc}
```

### Signals (`tests/signal_variables_test.pycir`)

```
$V = voltage, in
$I = current, R1
$P = {$V * $I}
#circuit
V1, in, 0, SIN(0 10 1k)
R1, in, 0, 100
#sim
@output: $P
@output: frequency, $P
```

Check: the power V²/R peaks at 10²/100 = 1 W, and its frequency is 2 kHz, double the sine's, because both halves of each cycle give a peak.

### Voltage-controlled resistor (`tests/controlled_resistor_test.pycir`)

The circuit from section 6b. It settles where V = 10 · 1k / (1k + 100 + 1k·V), which gives 1000V² + 1100V − 10000 = 0, so V = 2.659751 V.

### Voltage-controlled oscillator (`tests/vco_test.pycir`)

A `SIN` whose frequency follows a charging capacitor's voltage, so the wave glides from 1 kHz up to 2 kHz. The expected values come from the exact formula (the integral of the frequency) and are checked to within 1 µV, so any mistake in the running angle shows up.

### Diodes and MOSFETs (`tests/diode_test.pycir`, `tests/mosfet_test.pycir`)

Each checks a few circuits against exact answers worked out by hand or by bisection:
- **Diodes:** a forward diode, a Zener regulator, and a full-wave bridge whose ripple is at 100 Hz.
- **MOSFETs:** saturation, triode, a PMOS, and a CMOS inverter whose input ramps with `{5 * $t / 1m}` and which switches at exactly half the supply.

`tests/current_feedback_test.pycir` checks component values that depend on a *current* signal, including a diode's.

### BJTs (`tests/bjt_test.pycir`)

Four transistors checked against the Ebers–Moll equations solved separately (with scipy): an NPN in the active region, a saturated NPN switch, a PNP, and a 4-resistor bias with an emitter resistor and an Early voltage. The first transistor also drives a 1 MΩ load through an uncharged 10 µF capacitor. At the very first, tiny start-up step that capacitor is almost a short circuit, which used to drown Newton's answer in rounding; Newton now works out each node's leftover current from each component's own current (`kcl` in each component file), so it stays exact.

### Coupled inductors (`tests/coupled_inductor_test.pycir`)

A two-winding transformer (k = 0.99) and a three-winding one inside a subcircuit, both fed from a 10 V, 1 kHz sine, checked against the coupled equations solved separately with scipy. The three-winding one is only physically possible with all three of its couplings together, so it also checks that the program doesn't judge a coupling before it has seen all of them.

### Automatic steps (`tests/auto_step_test.pycir`)

A 1 ns RC charge inside a 2 ms run, plus the ringing RLC, both with `@time_step: auto` and checked against their exact formulas. With a fixed step, the 1 ns start couldn't even be checked: `@at: 2ns` is shorter than any sensible fixed step.

### Automatic run length (`tests/settle_test.pycir`)

A 1 kHz sine into an RC and a 10 V step into another RC, with `@sim_time: auto`. The run must stop on a whole cycle (so `V(in)` is exactly 0) with both outputs at their settled values.

### Pulses (`tests/pulse_test.pycir`)

Two `PULSE` sources, each driving an RC, with `@time_step: auto`, checked against the exact answers (an RC driven by straight-line pieces has an exact solution). One is a repeating pulse with slow edges; the other is a single 1 µs pulse with 10 ns edges, 3 ms into a 12 ms run. Without landing on the pulse's corners, the steps would grow far longer than that pulse and step straight over it, and its two checks fail.

### SWEEP with combined and X-Y graphs

`tests/RLC_SWEEP_xy_test.pycir` sweeps a series RLC circuit through resonance and uses `@plot`, `@xlim`, `@ylabel` and `@x_axis`.
