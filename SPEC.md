# Single-lane tunnel controller: specification

> **Status: v1 draft.** Section structure follows the airlock worked
> example's SPEC.md. Everything marked *draft* awaits review by the group
> (through a PR) before any controller code. §3.4 is still to do.

Ids: J journeys, A/E alternative and exception flows, P properties,
M state machines, T transitions, D design decisions. They are cited in
TEST.md, in the code (`# Implements: …`) and in the tests (`# Verifies: …`).

## 1. Context

*Draft.* A single-lane tunnel joins a west road and an east road. Cars can
cross in only one direction at a time. The controller lets cars in from one
end at a time, and switches direction only once the tunnel is empty. A short
tunnel is assumed, which a normal car crosses in about 10 s (§2.4).

```mermaid
flowchart LR
    subgraph west["West end"]
        direction TB
        LW["light W\n(Red / Green)"]
        SW["waiting sensor W\n(stop line)"]
        EW["entry / exit\nsensors W"]
    end
    subgraph tunnel["Tunnel: one lane, one direction at a time"]
        lane["⟵ cars ⟶"]
    end
    subgraph east["East end"]
        direction TB
        LE["light E\n(Red / Green)"]
        SE["waiting sensor E\n(stop line)"]
        EE["entry / exit\nsensors E"]
    end
    west --- tunnel --- east
    siren(("siren\n(alarm)"))
    tunnel -.- siren
```
**Figure 1.** *The tunnel seen from above. At each end there is a light, a
waiting sensor at the stop line, and an entry sensor and an exit sensor at the
tunnel mouth. One siren serves both ends.*

- **Sensors (per end).**
  - The *waiting sensor* reports each car that reaches the stop line, once per
    car, also when the light is green.
  - The *entry sensor* reports each car that drives into the tunnel at that end.
  - The *exit sensor* reports each car that leaves the tunnel at that end.
- **Actuators.** One traffic light per end, `Red` or `Green` (no amber), and
  one siren for the alarm.
- **Users.** The drivers. They stop at a red light, drive in on green, and
  cross without stopping and without overtaking. The faults considered are:
  a car stuck in the tunnel (E1); a driver who runs the red, after stopping at
  the stop line or after being missed by the waiting sensor (E2); and a car
  that stalls at the stop line and never drives in (A1, P3, P4). A maintenance operator
  restarts the system after an alarm; restarting is outside the controller
  (§2.4).

## 2. Requirements

### 2.1 Functional requirements

#### Table 1. Users' journeys

| # | Journey (one sentence) |
|---|---|
| J1 | *draft* A car arrives at an end with the tunnel empty, gets green, crosses, and leaves at the other end. |
| J2 | *draft* Several cars cross in the same direction while their end is green (a platoon), including cars that reach the stop line while it is already green. |
| J3 | *draft* A car arrives while cars are crossing in the other direction, waits, and gets green once the last of them has left. |

#### Table 2. Alternative and exception flows

| # | Flow | In journey | What the controller does |
|---|---|---|---|
| A1 | *draft* Cars keep arriving at the green end while the other end waits | J2, J3 | after `MAX_GREEN` the green end turns red, and asks again if cars are still waiting there. The other end gets green once the tunnel is empty (P4, P3) |
| A2 | *draft* Both ends request the lane at about the same moment | J1, J3 | the first request to reach the coordinator is served, and the other end waits its turn (D7) |
| E1 | *draft* A car does not leave within `CROSS_TIMEOUT` of entering (a stuck car, or a missed exit sensor) | J1–J3 | the alarm latches: both lights red, siren on, every later event ignored until restart (P5, P7, D10) |
| E2 | *draft* A car enters at a red end | any | the alarm latches, as in E1, and the entry is logged as a `Violation` (P6, P7, D12) |

### 2.2 Non-functional requirements: temporal properties

*Draft.* Each property is one sentence that can be checked on a log. Times are
named values. A property holds under the assumptions stated with it and in
§2.4.

**Named times.**

| Name | Value | Where it comes from |
|---|---|---|
| `CROSS` | about 10 s | assumption (§2.4): the time a normal car takes to cross. Not a controller parameter |
| `CROSS_TIMEOUT` | 20 s | 2 × `CROSS`: a car slower than half the normal speed counts as stuck |
| `MAX_GREEN` | 30 s | longest a green end keeps the lane while the other end waits. Long enough for a platoon, short enough to keep `WAIT_LIMIT` near one minute |
| `WAIT_LIMIT` | 70 s | `MAX_GREEN` + 2 × `CROSS_TIMEOUT`: derived under P3 |

#### Table 3. Temporal properties

| # | Kind | Property | Hazard if violated |
|---|---|---|---|
| P1 | safety | *draft* The two lights are never `Green` at the same time. | head-on collision in the tunnel (severe) |
| P2 | safety | *draft* An end turns `Green` only when the tunnel is empty: every car reported entering (`CarIn`, or `Violation` for a car that entered on red) has been seen leaving (`CarOut`). | a car meets cars still inside, possibly oncoming (severe) |
| P3 | bounded response | *draft* An end that requests the lane turns `Green` within `WAIT_LIMIT` = 70 s of its `Request`, unless an alarm comes first. Assumes every car leaves within `CROSS_TIMEOUT` of entering (otherwise E1 applies). | drivers wait for ever at a red light (medium) |
| P4 | timing | *draft* A `Green` end turns `Red` within `MAX_GREEN` = 30 s of the later of two events: the other end's `Request`, and its own `Light(Green)`. While cars keep waiting at the green end, it does not turn red before `MAX_GREEN`. Unless an alarm comes first. | the other end is starved (P3); a premature switch cuts a platoon short (low) |
| P5 | robustness | *draft* If a car has not been seen leaving `CROSS_TIMEOUT` = 20 s after it entered, the alarm sounds at that moment, and only then (E1). Assumes cars leave in the order they entered (no overtaking) and a working car crosses in about `CROSS`. | a stuck car blocks the tunnel with no warning, or false alarms stop traffic for nothing (medium) |
| P6 | safety | *draft* A car entering at a `Red` end is reported as a `Violation`, and the alarm follows it, with no light turning green in between (E2). No time bound: it is an order of events, checked on the log. Assumes the entry sensor detects every car. | a red-light runner goes unnoticed and may meet oncoming traffic (high) |
| P7 | safety | *draft* After the alarm has sounded, no light turns `Green` (until restart). | traffic resumes past a stuck car or a violation (severe) |

**Derivation of `WAIT_LIMIT` (P3).** P3 is measured from an end's `Request`
to its `Light(Green)`. In the worst case, end X requests while the lane is
draining, and the other end Y is ahead of it in the queue (D7). X then waits:
1. for the drain, at most `CROSS_TIMEOUT`: the last car inside entered at most
   that long ago, and leaves within it by assumption;
2. while Y is green, at most `MAX_GREEN`: Y is revoked then, because X is
   queued (T24, T16), or it releases earlier (D8);
3. for the second drain, at most `CROSS_TIMEOUT`.

Total: `MAX_GREEN + 2 × CROSS_TIMEOUT` = 30 + 2 × 20 = 70 s. A request made
while the lane is held, or while it is draining with an empty queue, waits
less. Message delays are a few milliseconds and are absorbed by the test
tolerance (TEST.md 3.4).

**Kinds.** All seven are temporal properties: statements about the valid
traces of events over time, checkable on the event log.
- **Safety properties (nothing bad ever happens):** P1, P2, P6 and P7. They
  are checked over each whole log, since a gap (`...`) in an expected log can hide
  a violation (TEST.md, criterion 2). The protocol of §3.1 is what makes them
  hold.
- **Real-time properties (something good happens within a time limit, that
  is, bounded liveness):** P3 to P5. P4 and P5 also have a lower bound ("not
  before", "only then"), which is a safety property in its own right.

### 2.3 Main journey, as the user sees it

*Draft.* J1 between a driver and the tunnel, with the properties and times
of §2.2. Section 3.2 adds the interactions inside the tunnel.

```mermaid
sequenceDiagram
    actor D as driver
    participant T as tunnel (west end)
    Note left of D: arrives at the west stop line
    D->>T: waits at the stop line
    Note right of T: P3: Green within WAIT_LIMIT = 70 s<br/>(at once if the tunnel is empty)
    T->>D: Green
    D->>T: drives in
    T->>D: Red (no other car waiting, D8)
    Note right of T: P5: out within CROSS_TIMEOUT = 20 s,<br/>or the alarm sounds
    D->>T: leaves at the east end
```
**Figure 2.** *Sequence diagram of the main journey, J1, as the driver sees
it. A driver who finds the light green drives in without stopping (J2).*

### 2.4 Constraints, assumptions and exclusions

*Draft.*

**Constraints on the solution.**
- Python 3.12, standard library only (plus pytest, ruff and mypy for the checks).
- One OS thread per component, with bounded blocking queues. No asyncio.
- The controller uses the real clock, and is given all its times at start (D6).

**Assumptions about the environment.**
- A normal car crosses in about `CROSS` = 10 s. Cars never overtake in the
  tunnel, so they leave in the order they entered (needed by D11).
- Drivers stop at red, and drive in only on green, except in fault E2.
- Every car passes the waiting sensor before the entry sensor, also when the
  light is green, and each sensor reports each car exactly once. The one
  exception considered is a red-light runner the waiting sensor misses (E2,
  M1 T8).
- A car at the head of the line at a green light normally drives in within a
  few seconds. A car that stalls there and never drives in is considered: the
  other end still gets the lane within `WAIT_LIMIT`, through `MAX_GREEN`
  (P3, P4). While nobody waits at the other end, the stalled end keeps the
  lane and stays green, for as long as the car stays there (D3): nobody is
  kept waiting by it.
- The lights and the siren do what they are told. Sensor events from one end
  reach that end in the order they happened.
- Messages from one component to another arrive in the order they were sent
  (each inbox is a FIFO queue, §3.1). For example, an end's `CarIn` always
  reaches the coordinator before the `Released` that follows it (T6). There
  is no order between messages from different senders (D7).
- Cars only drive through the tunnel. Nobody stops or turns back inside it,
  except a stuck car (E1).

**Exclusions (left out of the model).**
- Amber lights, pedestrians, cyclists, and vehicle length or type: a car is a
  point counted at each sensor.
- A missed entry detection, or a ghost exit (an exit with no car inside):
  ghost exits are ignored (M2), and a missed entry can hide a stuck car.
- A car reversing out of the end it entered.
- Recovering from an alarm. The alarm latches (D10), and an operator
  restarts the system, which is outside the controller.
- Lost, duplicated or delayed messages between components, and faults in the
  lights or the siren.
- An adaptive `CROSS_TIMEOUT` learned from measured crossings. A fixed,
  named value keeps P5 checkable and the logs deterministic (possible future
  work).
- Emergency vehicles, priorities, and time-of-day schedules.

## 3. Design

> *Draft (step 2): M1, M2, Table 4, the protocol and the S1 diagram, for review.*

### 3.1 Structure

*Draft.* Each box in Figure 3 is an active object (`name : Class`) with its
own thread and a single bounded inbox that receives the messages of all its
links (D4). The objects share no memory. A line is a link, labelled with the
messages it carries (↓ from the upper object to the lower one, ↑ the other
way). The dashed object is the environment: the cars, played by the test
driver.

```mermaid
flowchart TB
    cars((cars))
    hwW["west hardware : EndHardware (fake)"]
    hwE["east hardware : EndHardware (fake)"]
    W["W : EndController"]
    E["E : EndController"]
    C["C : LaneCoordinator"]
    siren["siren : Siren (fake)"]
    cars ---|"arrive, enter, leave ↓\n↑ Green, Red"| hwW
    cars ---|"arrive, enter, leave ↓\n↑ Green, Red"| hwE
    hwW ---|"CarWaiting, Entered, Exited ↓\n↑ Light"| W
    hwE ---|"CarWaiting, Entered, Exited ↓\n↑ Light"| E
    W ---|"Request, Released, CarIn, CarOut, Violation ↓\n↑ Granted, Revoke, AllRed"| C
    E ---|"Request, Released, CarIn, CarOut, Violation ↓\n↑ Granted, Revoke, AllRed"| C
    C ---|"Alarm ↓"| siren
    classDef env stroke-dasharray: 5 5
    class cars env
```
**Figure 3.** *Communication diagram (adapted): the active objects at run time
and the messages they exchange. `W` and `E` are two instances of the same
class and state machine (M1).*

**The shared resource and its protocol.** The resource is the lane. The
coordinator owns it and records a holder (the end whose light may be green),
the number `n` of cars inside, and a FIFO queue of the ends that are waiting.
The protocol:

1. **Request.** When a car is waiting at a red end, the end sends `Request`
   (M1 T1, T7).
2. **Grant.** The coordinator grants the lane (`Granted`) only when it has no
   holder and no car is inside (`n = 0`). Requests are served in the order
   they reach its inbox (D7). The granted end turns green (T3).
3. **Use.** Each car that enters at the green end is forwarded as `CarIn`.
   Each car that leaves at the far end is forwarded by that end as `CarOut`.
   The coordinator counts `n` from these two messages (D1).
4. **Release.** The holder turns red and sends `Released` once every waiting
   car has entered (T6, D8). It also does so on `Revoke`, which the
   coordinator sends when the other end has waited `MAX_GREEN` (T16, D3). If
   the holder still has cars waiting, it then requests again (T7).
5. **Drain.** After the release, the coordinator waits until the last car has
   left (`n` back to 0) before granting the next end (T17–T24).
6. **Alarm.** If a car is not out within `CROSS_TIMEOUT`, or an end reports a
   car entering on red (`Violation`), the coordinator latches the alarm. It
   sounds the siren and sends `AllRed` to both ends (T25, T26, D10).

P1 and P2 follow from rule 2: at most one end ever holds the lane, an end is
green only while it holds it, and the lane is granted only when it is empty.

#### Table 4. Messages

*Draft.* What is logged, and by whom (D9):
- the ends log what they receive from their hardware (`In`) and everything they send (`Out`);
- the coordinator logs what it sends (`LaneOut`) and its own timeouts (`LaneIn`);
- messages from an end to the coordinator are logged once, by the end;
- messages between the cars and the hardware are not logged.

Each component logs a transition's outputs before it sends them (D9), so the
log follows causality and the expected logs are deterministic.

| Message | From → to | Meaning | In the log |
|---|---|---|---|
| arrive, enter, leave | cars → hardware | a car reaches the stop line, drives in when green, leaves at the far end | not logged |
| `Green`, `Red` | hardware → cars | the light the drivers see | not logged |
| `CarWaiting` | hardware → end | the waiting sensor: one event per car at the stop line (also on green) | `In(W, CarWaiting)` |
| `Entered` | hardware → end | the entry sensor: a car drove into the tunnel at this end | `In(W, Entered)` |
| `Exited` | hardware → end | the exit sensor: a car left the tunnel at this end | `In(E, Exited)` |
| `Light(Green)`, `Light(Red)` | end → hardware | set this end's light | `Out(W, Light(Green))` |
| `Request` | end → coordinator | a car is waiting: ask for the lane | `Out(W, Request)` |
| `Released` | end → coordinator | this end is red again and gives the lane back | `Out(W, Released)` |
| `CarIn` | end → coordinator | a car entered here (forwarded `Entered`) | `Out(W, CarIn)` |
| `CarOut` | end → coordinator | a car left here (forwarded `Exited`) | `Out(E, CarOut)` |
| `Violation` | end → coordinator | a car entered while this end was red | `Out(W, Violation)` |
| `Granted` | coordinator → end | this end now holds the lane | `LaneOut(Granted(W))` |
| `Revoke` | coordinator → end | give the lane back (`MAX_GREEN` expired) | `LaneOut(Revoke(W))` |
| `AllRed` | coordinator → end | the alarm is latched: go red and stay red | `LaneOut(AllRed(W))` |
| `Alarm` | coordinator → siren | sound the siren | `LaneOut(Alarm)` |
| `StartTimer(Cross, ms)` | coordinator → its cross timer | add a deadline `ms` from now (one per car inside, FIFO) (D11) | `LaneOut(StartTimer(Cross, 20000))` |
| `StopTimer(Cross)` | coordinator → its cross timer | remove the oldest deadline (the car that left) | `LaneOut(StopTimer(Cross))` |
| `ClearTimer(Cross)` | coordinator → its cross timer | remove every deadline: the alarm has latched, and no car is waited for any more (T25, T26) | `LaneOut(ClearTimer(Cross))` |
| `Timeout(Cross)` | cross timer → coordinator | the oldest deadline passed: a car is late | `LaneIn(Timeout(Cross))` |
| `StartTimer(MaxGreen, ms)` | coordinator → its green timer | start (or restart) the `MAX_GREEN` timer | `LaneOut(StartTimer(MaxGreen, 30000))` |
| `StopTimer(MaxGreen)` | coordinator → its green timer | stop it; nothing happens if it is not running | `LaneOut(StopTimer(MaxGreen))` |
| `Timeout(MaxGreen)` | green timer → coordinator | the other end has waited `MAX_GREEN` | `LaneIn(Timeout(MaxGreen))` |

Times in the log are in milliseconds, in real time (§2.2: `CROSS_TIMEOUT` = 20 000, `MAX_GREEN` = 30 000).

### 3.2 Main scenario with internal interactions (S1)

*Draft.* One car crosses from west to east with the tunnel empty (J1). The
expected log of S1 is copied from this diagram (TEST.md 3.3).

```mermaid
sequenceDiagram
    actor Car as car
    participant HW as west hardware
    participant W as W (end)
    participant C as C (coordinator)
    participant E as E (end)
    participant HE as east hardware
    Note left of Car: t = 0 ms
    Car->>HW: arrive
    HW->>W: CarWaiting
    Note over W: T1
    W->>C: Request
    Note over C: T12
    C->>W: Granted
    Note over W: T3
    W->>HW: Light(Green)
    HW->>Car: Green
    Car->>HW: enter
    HW->>W: Entered
    Note over W: T6 (no car waiting any more)
    W->>C: CarIn
    W->>HW: Light(Red)
    W->>C: Released
    HW->>Car: Red
    Note over C: T13
    C->>C: StartTimer(Cross, CROSS_TIMEOUT)
    Note over C: T17 (n = 1: drain)
    C->>C: StopTimer(MaxGreen)
    Note left of Car: t ≈ CROSS (fake crossing time)
    Car->>HE: leave
    HE->>E: Exited
    Note over E: T10
    E->>C: CarOut
    Note over C: T20, then T22 (queue empty: Free)
    C->>C: StopTimer(Cross)
```
**Figure 4.** *Sequence diagram of the main scenario S1, with the
interactions inside the tunnel. W turns red as soon as its only car has
entered (D8), and the coordinator frees the lane once that car has left.*

Expected log of S1, as it follows from Figure 4 (shown here for review; the
file itself is written in the test-first step):

```text
In(W, CarWaiting)
Out(W, Request)
LaneOut(Granted(W))
Out(W, Light(Green))
In(W, Entered)
Out(W, CarIn)
Out(W, Light(Red))
Out(W, Released)
LaneOut(StartTimer(Cross, 20000))       # P5: CROSS_TIMEOUT
LaneOut(StopTimer(MaxGreen))
In(E, Exited)
Out(E, CarOut)
LaneOut(StopTimer(Cross))
```

### 3.3 State machines

Each machine is a decision function `step(state, message) -> (state, actions)`
with no I/O, threads or clock (D4). Every message with no transition in the
current state is ignored: it is logged, and nothing else happens (D5).

#### M1 – end controller (W, E)

*Draft.* Variable: `waiting`, the number of cars at this end's stop line that
have not entered yet. Invariant: `waiting ≥ 1` in `Requesting` and `Green`,
and `waiting = 0` in `Idle`.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Operating
    state Operating {
        [*] --> Idle
        Idle --> Requesting: T1 CarWaiting / waiting = 1, Request
        Requesting --> Requesting: T2 CarWaiting / waiting += 1
        Requesting --> Green: T3 Granted / Light(Green)
        Green --> Green: T4 CarWaiting / waiting += 1
        Green --> Green: T5 Entered [waiting > 1] / waiting -= 1, CarIn
        Green --> Idle: T6 Entered [waiting = 1] / waiting = 0, CarIn, Light(Red), Released
        Green --> Requesting: T7 Revoke / Light(Red), Released, Request
        Idle --> Idle: T8 Entered / Violation
        Requesting --> Requesting: T9 Entered / Violation
    }
    Operating --> Alarm: T11 AllRed / Light(Red)
```
**Figure 5.** *State machine M1, of an end controller, with transitions T1 to
T11. T10 is an internal transition of `Operating`: `Exited / CarOut`, in every
substate, with no change of state. `Alarm` is latched (D10).*

Ignored messages (D5):
- `Granted` in `Idle` and `Green`: the coordinator never sends it there.
- `Revoke` in `Idle` and `Requesting`: this happens in normal operation, when
  the end released the lane on its own (T6) just as the coordinator sent
  `Revoke`.
- every message in `Alarm`.

#### M2 – lane coordinator

*Draft.* Variables: `holder` (W, E or none), `n` (cars inside, ≥ 0), and
`queue` (waiting ends, FIFO, without repeats). `Free` means no holder,
`n = 0` and an empty queue. `Held` means there is a holder, and every car
inside entered at the holder's end. `Draining` means there is no holder and
`n > 0`.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Operating
    state Operating {
        state empty <<choice>>
        [*] --> Free
        Free --> Held: T12 Request(d) / holder = d, Granted(d)
        Held --> Held: T13 CarIn(d) [d = holder] / n += 1, StartTimer(Cross)
        Held --> Held: T14 CarOut(d) [d ≠ holder, n > 0] / n -= 1, StopTimer(Cross)
        Held --> Held: T15 Request(d) [d ≠ holder, queue empty] / queue = [d], StartTimer(MaxGreen)
        Held --> Held: T16 Timeout(MaxGreen) / Revoke(holder)
        Held --> Draining: T17 Released(d) [d = holder, n > 0] / StopTimer(MaxGreen), holder = none
        Held --> empty: T18 Released(d) [d = holder, n = 0] / StopTimer(MaxGreen), holder = none
        Draining --> Draining: T19 CarOut(d) [n > 1] / n -= 1, StopTimer(Cross)
        Draining --> empty: T20 CarOut(d) [n = 1] / n = 0, StopTimer(Cross)
        Draining --> Draining: T21 Request(d) [d not in queue] / append d to queue
        empty --> Free: T22 [queue empty]
        empty --> Held: T23 [queue = d] / holder = d, queue = [], Granted(d)
        empty --> Held: T24 [queue = d, e] / holder = d, queue = [e], Granted(d), StartTimer(MaxGreen)
    }
    Operating --> Alarm: T25 Timeout(Cross) / ClearTimer(Cross), StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm
    Operating --> Alarm: T26 Violation(d) / ClearTimer(Cross), StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm
```
**Figure 6.** *State machine M2, of the lane coordinator, with transitions T12
to T26. `empty` is a choice, reached when the lane has no holder and no car
inside. `StartTimer(Cross)` and `StartTimer(MaxGreen)` stand for
`StartTimer(Cross, CROSS_TIMEOUT)` and `StartTimer(MaxGreen, MAX_GREEN)`.
`Alarm` is latched (D10).*

Notes:
- In `Held` the queue holds at most the other end. In `Draining` it can hold
  both ends: the end that was revoked asks again behind the one that waited
  (T7, T21). That is why T24 starts `MAX_GREEN` for the end left in the queue.
- In T18, `n = 0` at a release happens only after a `Revoke`, when every car
  that entered during the green has already left (or none entered, as with a
  stalled car, S8). After T6, the car that just entered is still inside.
- T25 and T26 stop every timer, so that none runs in `Alarm` (D10). The
  deadline that fired in T25 is only the oldest one: with more than one car
  inside, the others are still pending, so `ClearTimer(Cross)` removes them
  all, and not `StopTimer(Cross)`, which removes only the oldest (S11).

Ignored messages (D5):
- `Request` from the holder, or from an end already in the queue.
- `Released` from an end that is not the holder: a correct end never sends
  it, but the coordinator does not rely on that.
- `CarIn` in `Free` and `Draining`, and from an end that is not the holder:
  an end forwards `CarIn` only while green, and an end on red sends
  `Violation` instead.
- `CarOut` with `n = 0` (a ghost exit: excluded in §2.4).
- `Timeout(MaxGreen)` outside `Held` (it is always stopped before then).
- every message in `Alarm`.

### 3.4 Implementation modules and dependencies

*Draft (written with S1).* The package is `src/tunnel/`; the test driver is
in `tests/`.

#### Table 5. Modules

| Module | Responsibility | Ids |
|---|---|---|
| `messages.py` | every message of Table 4, as `Enum`s and frozen dataclasses; `str()` is the log form | Table 4, D9 |
| `inbox.py` | bounded inboxes: `QUEUE`, `POLL`, `PUT_TIMEOUT`; `send` and `receive`, always with a timeout | D4 |
| `times.py` | the required times (`CROSS_TIMEOUT`, `MAX_GREEN`, `WAIT_LIMIT`) and `Times`, given at start | §2.2, D6 |
| `run_context.py` | the only shared state: clock (monotonic), event log (behind a lock), stop flag, thread failures | D9 |
| `end_controller.py` | M1: `step` (decision function) and `EndController` (its thread) | M1, T1–T11 |
| `lane_coordinator.py` | M2: `step` and `LaneCoordinator` (its thread, which also keeps the cross and green timers) | M2, T12–T26, D11 |
| `hardware.py` | `EndHardware`: fake sensors, light and line of cars of one end (TEST.md 3.2) | — |
| `system.py` | `start(times, config, context)`: creates every inbox and thread; `System.stop()` joins them | Figure 3 |
| `tests/scenario_runner.py` | parses a scenario, plays the arrivals, returns the log converted to real time | TEST.md 3.1 |
| `tests/log_checks.py` | whole-log checks of P1, P2, P6, P7 | P1, P2, P6, P7 |
| `tests/test_scenarios.py` | runs every scenario, then tracecheck and the whole-log checks | TEST.md 3.1 |

```mermaid
flowchart TB
    system --> end_controller & lane_coordinator & hardware
    end_controller --> messages & inbox & run_context & hardware
    lane_coordinator --> messages & inbox & run_context & times
    hardware --> messages & inbox & run_context
    system --> times & run_context
    runner["tests/scenario_runner"] --> system
```
**Figure 7.** *Module dependencies (an arrow means "imports"). `end_controller`
imports `hardware` only for the type of the hardware's inbox.*

**Implementation choices.**
- **Timers.** The cross timer (one deadline per car, FIFO, D11) and the green
  timer are kept by the coordinator's thread, not by separate threads. The
  thread blocks on its inbox for at most the time to the next deadline, and
  feeds an expired deadline to `step` as `Timeout(...)`, logged as `LaneIn`.
- **`step` of M2 takes the times** as a third, constant argument, so that
  `StartTimer` carries its duration while the function stays pure.
- **Logging (D9).** A thread logs all the outputs of a transition, then sends
  them. The ends log only hardware events as `In`; the coordinator's commands
  are logged once, by the coordinator.
- **Failures.** A thread that raises records the error in the run context,
  which sets the stop flag; the error is re-raised, and the test fails with it.
- **Speed.** The test driver divides every time by `SPEED`, and converts the
  log back: each time stamp, and the duration inside `StartTimer(...)`.

#### Implementation constants

| Name | Value | Meaning |
|---|---|---|
| `QUEUE` | 16 | capacity of each inbox. A full inbox is a bug |
| `POLL` | 100 ms (real, not scaled) | longest a thread blocks on its inbox before checking the stop flag |
| `PUT_TIMEOUT` | 1 s (real) | how long `send` waits on a full inbox before failing with `queue.Full` |
| `JOIN_TIMEOUT` | 2 s (real) | how long `stop` waits for each thread; a thread still alive fails the test |

### 3.5 Summary of design decisions

#### Table 6. Design decisions and their rationale

| # | Decision | Rationale |
|---|---|---|
| D1 | *draft* Occupancy by counting entry/exit events in the coordinator | allows platoons; a miscount surfaces as `CROSS_TIMEOUT` (P5) |
| D2 | *draft* Lights are Red/Green only | smaller model; safety from drain-before-switch (P2) |
| D3 | *draft* `MAX_GREEN` applies only when the other end is waiting | bounded wait (P3) without needless switching |
| D4 | *draft* Decision functions are pure (no I/O, threads, clock) | reviewable line by line against M1/M2 |
| D5 | *draft* Events with no transition in a state are ignored (logged, no output), except a car entering on red (P6) | robustness, design conformance |
| D6 | *draft* Times are given to the system at start | tests run faster with shorter times |
| D7 | *draft* Requests are served first come, first served: in the order they reach the coordinator's inbox | the single inbox already orders them; no extra state. S5 accepts either order (`or`) |
| D8 | *draft* An end gives the lane back as soon as no car is waiting at it (T6), not only on `Revoke` | an idle end never holds the lane; `MAX_GREEN` only matters under continuous traffic |
| D9 | *draft* Each message is logged once: hardware events by the receiving end, messages between components by the sender, timeouts by their owner. A transition's outputs are logged before they are sent | the actual log follows causality, so expected logs need `or` only for real races |
| D10 | *draft* The alarm is latched: all red, siren on, every timer stopped (`ClearTimer(Cross)`, `StopTimer(MaxGreen)`), every later event ignored, until the system is restarted (recovery excluded, §2.4) | smallest safe model; same choice as the airlock's latched fault |
| D11 | *draft* `CROSS_TIMEOUT` follows the oldest car inside: one deadline per car, kept FIFO by the cross timer (`StartTimer(Cross)` per entry, `StopTimer(Cross)` per exit, `ClearTimer(Cross)` when the alarm latches) | single lane with no overtaking means cars leave in the order they entered; the decision function stays clock-free and the log deterministic |
| D12 | *draft* An end that detects a car entering on red reports `Violation`; only the coordinator drives the alarm | one owner for the alarm; the end is the one that knows its light |
| D13 | *draft* The lane is granted only when it is empty (`n = 0`), even to the end the cars inside came from | one simple rule makes P2 hold and keeps M2 small (no "same direction" case) |
