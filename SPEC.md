# Single-lane tunnel controller: specification

> **Status: Issue #1 grant and alarm safety contract (draft).** Section
> structure follows the airlock worked example's SPEC.md. This draft defines
> the architectural and protocol changes for **Issue #1**, to be implemented in
> **Issue #2** (and kept separate from **Issue #5**). Existing baseline code
> and `scenarios/s1–s11` expected logs reflect the v1 baseline prior to
> Issue #2; baseline failing evidence for the grant/alarm race is kept
> separate from this contract.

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
| P1 | safety | *draft* The two modeled applied lights (`light_W`, `light_E` in M2, logged as `LaneOut(Light(d, Green))` / `LaneOut(Light(d, Red))`) are never `Green` at the same time. | head-on collision in the tunnel (severe) |
| P2 | safety | *draft* An end turns `Green` (`LaneOut(Light(d, Green))`) only when the tunnel is empty at the M2 serialization point: every car observed entering (`LaneIn(Entered(d))`, counted once even when classified as `Violation(d)`) has been seen leaving (`LaneIn(Exited(d))`). | a car meets cars still inside, possibly oncoming (severe) |
| P3 | bounded response | *draft* An end that requests the lane (`Out(d, Request)`) turns `Green` (`LaneOut(Light(d, Green))`) within the logical bound `WAIT_LIMIT` = 70 s plus an explicit bounded runtime allowance `RUNTIME_BUDGET` for non-overlapping message handoffs, wakeups, and processing, unless an alarm comes first. Assumes every car leaves within `CROSS_TIMEOUT` of entering (otherwise E1 applies) and runtime scheduling stays within `RUNTIME_BUDGET`. | drivers wait for ever at a red light (medium) |
| P4 | timing | *draft* A `Green` end turns `Red` (`LaneOut(Light(d, Red))`) within `MAX_GREEN` = 30 s of the later of two events: M2's accepted competing `Request` (`LaneIn(Request(other))`), and its own `LaneOut(Light(d, Green))`. While cars keep waiting at the green end, it does not turn red before `MAX_GREEN`. Unless an alarm comes first. | the other end is starved (P3); a premature switch cuts a platoon short (low) |
| P5 | robustness | *draft* If a car has not been seen leaving (`LaneIn(Exited(d))`) strictly before `t_entry + CROSS_TIMEOUT` (20 s after `LaneIn(Entered(d))` / `LaneOut(StartTimer(Cross, 20000))`), `LaneIn(Timeout(Cross))` fires at `t_entry + CROSS_TIMEOUT` (deadline wins a simultaneous observation tie) and `T25` executes atomically at that common effective deadline (`ClearTimer(Cross)`, `StopTimer(MaxGreen)`, both modeled reds, `Alarm` latch, `LaneOut(Alarm)`), unless an alarm already latched (E1). Assumes cars leave in the order they entered (no overtaking) and a working car crosses in about `CROSS`. | a stuck car blocks the tunnel with no warning, or false alarms stop traffic for nothing (medium) |
| P6 | safety | *draft* A car observed entering at a `Red` modeled light while M2 is in `Operating` (`LaneIn(Entered(d))` or `LaneIn(Entered(d, unreported))` with `light[d] = Red`) is classified as `LaneOut(Violation(d))` at the M2 serialization point, and `LaneOut(Alarm)` follows it in the same atomic transition (`T26`), with no `LaneOut(Light(..., Green))` in between (E2). Post-latch entries in `Alarm` are ignored (`D5`, `D10`). No time bound: it is an order of events, checked on M2's projected log. Assumes the entry sensor detects every car. | a red-light runner goes unnoticed and may meet oncoming traffic (high) |
| P7 | safety | *draft* After `LaneOut(Alarm)` has been committed (from the start of `T25`/`T26`), no light turns `Green` (`LaneOut(Light(..., Green))`) until restart. | traffic resumes past a stuck car or a violation (severe) |

**Derivation of `WAIT_LIMIT` (P3) and `RUNTIME_BUDGET`.** P3 is measured from the
sender-end `Out(X, Request)` to M2's committed `LaneOut(Light(X, Green))`
(FIFO fairness, D7). Total elapsed time decomposes into the **maximum sum of
modeled waits** (`WAIT_LIMIT = 70 s`) plus a separate, **assumed bounded
runtime budget** (`RUNTIME_BUDGET`) for all remaining **disjoint
(non-overlapping) critical-path intervals** of runtime processing, timer
lateness, and message delivery:

1. **Logical model (`WAIT_LIMIT = MAX_GREEN + 2 × CROSS_TIMEOUT` = 70 s):**
   - *Drain 1 (`≤ CROSS_TIMEOUT = 20 s`):* the last car inside entered at most
     `CROSS_TIMEOUT` ago and leaves before `t_entry + CROSS_TIMEOUT` by
     assumption (otherwise `T25` latches `Alarm`, exempting P3).
   - *`Y` green (`≤ MAX_GREEN = 30 s`):* if `Y` is ahead of `X`, `Y` holds
     `Light(Y, Green)` for at most `MAX_GREEN` after `t_overlap` before `T16`
     commits `Light(Y, Red)` and enters `Held.Closing` (or `Y` releases
     earlier via `T6`, D8).
   - *Drain 2 (`≤ CROSS_TIMEOUT = 20 s`):* every car that entered under `Y`
     leaves within `CROSS_TIMEOUT` of its entry (`T16a`, `T19`/`T20`).
2. **Disjoint critical-path runtime allowance (`RUNTIME_BUDGET`):**
   *General rule:* `RUNTIME_BUDGET` covers the sum of all critical-path
   sub-intervals between `Out(X, Request)` and `LaneOut(Light(X, Green))`
   that are **not overlapped** by the modeled waits above (overlapping
   portions are already absorbed and not double-counted). Representative
   examples of such uncovered tails and phase-boundary intervals include:
   - any uncovered tail of `Out(X, Request)` → `LaneIn(Request(X))` (including
     when `X`'s request was enqueued during a drain or green and is dequeued/processed
     after the phase boundary);
   - drain-boundary exit processing and timer lateness (`hw` `Exited` enqueue,
     M2 wakeup, `T20`/`T23`/`T24` `Granted` dispatch, and `MaxGreen` expiry
     wakeup lateness at `T16`);
   - normal `T6` release (`CarEntered` → `Out(RequestRelease)` → `T17`/`T18`)
     or `Held.Closing` reconciliation (`LaneOut(Revoke(Y))` → `M1[Y]` →
     `Out(Y, RequestRelease)` → M2 `T17c`/`T18c`) whenever closing
     reconciliation finishes after the last exit (whether Drain 2 is zero or
     non-zero);
   - grant-and-activation handoffs (`LaneOut(Granted)` → `M1` wakeup/`Out(RequestGreen)`
     → M2 wakeup/`LaneIn(RequestGreen)` → `LaneOut(Light(Green))`) for `Y`
     and `X`.

`RUNTIME_BUDGET` is an explicit assumed bound on these disjoint runtime
intervals—not evidence that Python scheduling meets it, and distinct from
test `SLACK` (TEST.md §3.4). The bound assumes the runtime environment
supplies and validates a defensible upper budget for these remaining disjoint
intervals (for nominal test scenarios with shorter crossings, TEST.md §2 checks
`within WAIT_LIMIT = 70000` directly as a scenario-only regression budget).

**P5 timer epochs, tie rule, and time layers.**
- *Origin & common effective deadline:* `CROSS_TIMEOUT = 20 s` is measured from
  M2's modeled entry observation epoch `t_entry` (when M2 observes `LaneIn(Entered(d))`
  in `T13`, **before** logging or dispatch, so logging/dispatch never shifts
  the deadline). `t_due = t_entry + CROSS_TIMEOUT` is the common effective
  deadline for both `LaneIn(Timeout(Cross))` and M2's modeled `T25` shutdown.
- *P4 overlap epoch:* `MAX_GREEN = 30 s` is measured from `t_overlap`, the
  later of M2's `Light(d, Green)` commitment (`T12a`) and M2's accepted
  competing `Request` (`T15`), taken **after** the transition's lines are
  logged and before dispatch (issue #3). P4 is stated on the log lines
  `LaneOut(Light(d, Green))` and `LaneIn(Request(other))`, so the epoch must
  never be earlier than either of them: otherwise the lower bound ("not
  before `MAX_GREEN`") could fail on the log by the time logging takes, and
  tracecheck's `after` has no tolerance. Logging delays the deadline only by
  the time it takes to log one transition, inside `SLACK` for the upper bound.
  (The cross timer keeps the observation epoch `t_entry` that P5 defines.)
- *Tie rule & single-timer precedence:* At `now >= t_due`, the deadline wins
  a simultaneous M2 observation (`Timeout(Cross)` fires even if `Exited` is
  also waiting in M2's inbox at `t_due`; a timely exit must be observed
  strictly before `t_due`). M2 processes **one due timer at a time** and
  re-evaluates pending timers after each transition, with `Cross` (`T25`)
  taking precedence over `MaxGreen` (`T16`) if both are due.
- *Three time layers:* (1) *effective modeled deadline* (`t_entry + 20 s`),
  (2) *real log timestamps & tolerance* (`after 20000` lower bound; `within 20000`
  plus `SLACK = 1000 ms` test tolerance for thread scheduling), and
  (3) *downstream delivery* (`Alarm` to `siren`, `Light(Red)` to `hw`, `AllRed`
  to `M1` happen asynchronously after M2's `LaneOut(...)` log commitment).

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
  M2 T26).
- A car at the head of the line at a green light normally drives in within a
  few seconds. A car that stalls there and never drives in is considered: the
  other end still gets the lane within `WAIT_LIMIT`, through `MAX_GREEN`
  (P3, P4). While nobody waits at the other end, the stalled end keeps the
  lane and stays green, for as long as the car stays there (D3): nobody is
  kept waiting by it.
- The lights and the siren do what they are told within the modeled exclusions.
  Sensor events from one end reach their recipient in causal order:
  - For every non-`sneaks` car, `EndHardware` **successfully enqueues**
    `CarWaiting` to its `EndController` before reporting `Entered(d, reported=True)`
    to `LaneCoordinator`. Together with M2-before-M1 notification causality
    (`LightApplied(Green)` before any `CarEntered`, and all accepted
    `CarEntered` before `LightApplied(Red)`), `CarWaiting` always precedes
    its corresponding `CarEntered` in M1's FIFO inbox. For a `sneaks` car,
    no `CarWaiting` is sent and `Entered(d, reported=False)` is reported so M1
    does not decrement `waiting` if it enters on green.
  - For every crossing car, the entry `EndHardware` **successfully enqueues**
    `Entered` to `LaneCoordinator` **before** handing the car over to the exit
    `EndHardware` thread, proving per-car entry-before-exit causally,
    independent of crossing delay.
- Messages from one component to another arrive in the order they were sent
  (each inbox is a FIFO queue, §3.1). For example, `Out(d, Request)` is
  followed by `Out(d, RequestGreen)` on the same M1→M2 FIFO, and `LaneOut(Revoke(d))`
  precedes `LaneOut(LightApplied(d, Red))` on the M2→M1 FIFO. There is no order
  between messages from different senders (D7).
- **Modeled vs. hardware semantics, failure paths, and flagged design decision.**
  The normative guarantees P1, P2, P6, and P7 hold at **M2's serialized
  modeled entry observation (`LaneIn(Entered(d))`) and modeled light
  commitment (`light_W`, `light_E` / `LaneOut(Light(d, ...))`)**, under
  successful message processing.
  - *Async hardware notifications:* `Light(Green)` / `Light(Red)` sent from M2
    to `EndHardware` (`hwW`, `hwE`) are **asynchronous notifications** to the
    fake environment, not authoritative permission; expected traces must not
    claim driver-visible updates (`hw -> cars`) or physical actuation without
    log evidence, and no claim of physical ordering is made.
  - *Stale notified green:* Because `hwW` and `hwE` dequeue `Light(...)`
    asynchronously, `hw` can still hold a stale notified `Green` while
    `Light(Red)` is in flight (after `Revoke` or `Alarm`), or receive an
    already-dispatched `Green` ahead of `Red`. If a car drives in on that
    stale notified green, `hw[d]` sends `Entered(d)` to M2: in `Operating`
    with `light[d] = Red`, M2 classifies it at the serialization point as
    `Violation(d)` (`T26`) and latches `Alarm`; in `Alarm`, M2 logs
    `LaneIn(Entered(d))` and ignores it (`D5`, `D10`). (In the converse order,
    a physically red entry observed after a later same-end `Light(Green)` is
    observed as normal at the modeled boundary.)
  - *No fixed-delay or `ORDER_MARGIN` safety claim:* Under arbitrary
    asynchronous delivery between M2 and hardware, no fixed all-red delay
    suffices to guarantee physical-level ordering without acknowledgment or
    synchronous hardware coupling, and `ORDER_MARGIN` = 500 ms (TEST.md §3.3)
    is solely a test-scenario spacing rule to avoid random log interleaving
    across threads—never a protocol safety mechanism.
  - *Failure paths (fail loudly vs. dispatch):* D9 log commitment (`LaneOut(...)`)
    establishes **model safety** at the serialization point, not proven
    downstream delivery. If a destination inbox is full (`PUT_TIMEOUT`) or a
    thread raises, the run fails loudly (error recorded, stop flag set,
    re-raised); delivery errors are outside the command-delivery guarantee.
  - *Flagged choice for coordinator:* If the team requires preventing a
    stale notified green from triggering `Violation(d)` during `Revoke`, or
    requires guaranteed physical/delivery fault handling, an additional design
    decision is needed (e.g., an acknowledged/synchronous hardware light
    barrier, epoch/grace tags, or delivery-failure policy); under the current
    Issue #1 contract, M2's serialized `light[d]` is authoritative.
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
- Lost or duplicated messages, delivery faults or delays violating the stated
  timing assumptions (ordinary asynchronous notification delay between M2 and
  `EndHardware` is explicitly in scope above), and faults in the lights or
  the siren.
- An adaptive `CROSS_TIMEOUT` learned from measured crossings. A fixed,
  named value keeps P5 checkable and the logs deterministic (possible future
  work).
- Emergency vehicles, priorities, and time-of-day schedules.

## 3. Design

> *Draft (Issue #1 grant and alarm safety contract, for review before Issue #2
> implementation; separate from Issue #5).*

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
    hwW ---|"CarWaiting ↓"| W
    hwE ---|"CarWaiting ↓"| E
    hwW ---|"Entered(W), Exited(W) ↓\n↑ Light(Green), Light(Red)"| C
    hwE ---|"Entered(E), Exited(E) ↓\n↑ Light(Green), Light(Red)"| C
    W ---|"Request, RequestGreen, RequestRelease ↓\n↑ Granted, Revoke, LightApplied, CarEntered, AllRed"| C
    E ---|"Request, RequestGreen, RequestRelease ↓\n↑ Granted, Revoke, LightApplied, CarEntered, AllRed"| C
    C ---|"Alarm ↓"| siren
    classDef env stroke-dasharray: 5 5
    class cars env
```
**Figure 3.** *Communication diagram (Issue #1 contract): the active objects
at run time and the messages they exchange. `W` and `E` are two instances of
the same class and state machine (M1). `C` (M2) is the single serialization
point for entry/exit occupancy, applied lights, and alarm.*

**The shared resource and its protocol.** The resource is the lane. The
coordinator (`C`, M2) is the shared ordering point and owns:
- the **holder** (`W`, `E`, or `none`),
- both **applied lights** (`light_W`, `light_E` ∈ `{Red, Green}`, initially `Red`),
- **entry/exit occupancy** (`n`, cars inside, and the cross timer),
- the **FIFO queue** of waiting ends, and
- the **alarm** latch and siren.

Each `EndController` (`W`, `E`, M1) owns only its **waiting queue/count**
(`waiting` at its stop line) and requests grants and releases from `C`. It
stays consistent with `C` through `LightApplied(Green/Red)`, `CarEntered`, and
`AllRed`.

The protocol:

1. **Request.** When a car is waiting at an idle red end, the end sends
   `Request` (M1 T1, T8b).
2. **Grant and activation (normal grant control).** `C` grants the lane
   (`Granted`) only when it has no holder, no car is inside (`n = 0`), and no
   alarm is latched. `Granted` gives M1 **permission to request green**: M1
   responds with `RequestGreen` (T3). `C` checks authority (`d = holder`),
   occupancy (`n = 0`), and alarm (`Operating`) and commits the modeled light
   change `light[d] = Green` (T12a), sending `Light(Green)` to `hw[d]` and
   `LightApplied(Green)` to M1. If a competing `Request` is already queued when
   `Light(d, Green)` is applied (or arrives while `light[d] = Green`), `C`
   starts `MAX_GREEN` (T12a, T15).
3. **Use (causal entry/exit).** `EndHardware` sends `Entered(d)` and
   `Exited(d)` **directly to `C`** over one FIFO link per end. `C` classifies
   `Entered(d)` against its authoritative `light[d]`: if `Green`, `C`
   increments `n`, starts `CROSS_TIMEOUT`, and notifies M1 with `CarEntered`
   (T13); on `Exited(d)`, `C` decrements `n` and stops the oldest `Cross`
   deadline (T14, T19, T20).
4. **Release and revocation (normal handover vs. `MAX_GREEN` expiry).**
   - *Normal early release (`T6`):* Once M1's last waiting car has entered
     (`CarEntered(reported=True)` with `waiting = 1`, T6), M1 sends
     `RequestRelease` to `C`. `C` applies `light[d] = Red` (sending
     `Light(Red)` to `hw[d]` and `LightApplied(Red)` to M1) **before**
     releasing `holder = none` (`T17`, `T18`).
   - *`MAX_GREEN` expiry (`T16` → `Held.Closing`):* At the `MAX_GREEN`
     deadline (`T16`), `C` **commits modeled red in the same expiry transition**
     (`light[holder] = Red`, emitting `Revoke(holder)`, `Light(holder, Red)`,
     and `LightApplied(holder, Red)` in that order) and enters `Held.Closing`,
     retaining `holder` as a closing holder until `M1[holder]` reconciles its
     `waiting` count via `RequestRelease` (`T17c`/`T18c`, handled once) and
     refreshes its queue position (`T8b`, if `waiting > 0`). Any duplicate or
     late `RequestRelease` after `holder` is cleared is ignored (`D5`).
5. **Drain.** After `holder` is released, `C` waits until `n = 0` before
   granting the next queued end (T19–T24).
6. **Alarm (atomic shutdown).** If `Timeout(Cross)` fires (T25) or `C`
   observes `Entered(d)` while `light[d] = Red` (`Violation(d)`, T26), `C` in
   the **same atomic transition** without waiting for acknowledgments:
   clears every crossing deadline (`ClearTimer(Cross)`), stops `MAX_GREEN`
   (`StopTimer(MaxGreen)`), applies both reds (`light_W = Red`, `light_E = Red`,
   sending `Light(Red)` to `hwW`/`hwE` and `AllRed` to `W`/`E`), latches
   `Alarm` (and in `T26`, counts the violating entry once in `n += 1`, then
   freezes `n` in `Alarm`), and commits the siren command (`LaneOut(Alarm)`). No post-fault
   activation can take effect: any in-flight `RequestGreen` (before-siren
   activation attempt) or later `Request`/`RequestGreen` (after-siren
   attempt) arriving in `Alarm` is logged as `LaneIn(RequestGreen(d))` and
   ignored.

**Event generation, serialization, actuation, and log order.**
1. *Sensor event generation:* `EndHardware` emits `CarWaiting` to M1 and
   `Entered(d)` / `Exited(d)` directly to M2 (`C`).
2. *M2 processing and classification:* `C` dequeues one message at a time from
   its single inbox. At this common serialization point, `Entered(d)` is
   classified as a normal entry (`light[d] = Green`) or `Violation(d)`
   (`light[d] = Red`), and `RequestGreen(d)` is checked against authority,
   `n = 0`, and `Operating`.
3. *Modeled actuation:* `C` updates `light_W` / `light_E` in its own state
   atomically with the transition.
4. *Log commitment vs. dispatch and hardware effectiveness:* Following D9,
   `C` logs all outputs of a transition (`LaneOut(...)`) **before** dispatching
   (`inbox.put(...)`) them to `hw`, `W`/`E`, or `siren`. Thus `LaneOut(...)`
   records **M2's log commitment** at the serialization point, not receipt or
   physical actuation by the target thread. `EndHardware` receives
   `Light(Green)` / `Light(Red)` asynchronously and updates the light visible
   to fake cars when it dequeues that message; expected traces must not claim
   driver-visible updates or physical actuation without log evidence.
   Separately, `C` logs `LaneIn(RequestGreen(d))` when it dequeues
   `RequestGreen(d)` at the serialization point, distinguishing sender
   emission (`Out(d, RequestGreen)`) from M2 receipt/processing (including
   when ignored in `Alarm`).

P1, P2, P6, and P7 follow by design from M2 owning both applied lights,
occupancy, and the alarm latch at a single serialization point.

#### Table 4. Messages

*Draft.* What is logged, and by whom (D9):
- the ends log `CarWaiting` received from their hardware (`In`) and everything they send to `C` (`Out`);
- the coordinator logs `Entered` and `Exited` received from hardware (`LaneIn`), `Request` and `RequestGreen` dequeued at the serialization point (`LaneIn`), its own timeouts (`LaneIn`), its `Violation` classification (`LaneOut`), and everything it sends (`LaneOut`);
- messages between an end and the coordinator are logged once by the sender (`Out` / `LaneOut`), except `Request` and `RequestGreen`, which are also logged by the coordinator on receipt (`LaneIn(Request(d))`, `LaneIn(RequestGreen(d))`) to define the M2 receipt anchor and prove M2 delivery;
- messages between the cars and the hardware are not logged.

Each component logs a transition's outputs before it sends them (D9), so the
log follows causality and the expected logs are deterministic.

| Message | From → to | Meaning | In the log |
|---|---|---|---|
| arrive, enter, leave | cars → hardware | a car reaches the stop line, drives in when green, leaves at the far end | not logged |
| `Green`, `Red` | hardware → cars | the light the drivers see | not logged |
| `CarWaiting` | hardware → end | the waiting sensor: one event per car at the stop line (also on green) | `In(W, CarWaiting)` |
| `Entered` | hardware → coordinator | the entry sensor: a car drove into the tunnel (`reported=True` if preceded by `CarWaiting`, `False` if `sneaks`) | `LaneIn(Entered(W))` (or `LaneIn(Entered(W, unreported))` if `reported=False`) |
| `Exited` | hardware → coordinator | the exit sensor: a car left the tunnel at this end (direct, causal) | `LaneIn(Exited(E))` |
| `Request` | end → coordinator | a car is waiting: ask for the lane | `Out(W, Request)` (sent), `LaneIn(Request(W))` (dequeued at M2) |
| `RequestGreen` | end → coordinator | granted end asks coordinator to commit `Green` | `Out(W, RequestGreen)` (sent), `LaneIn(RequestGreen(W))` (dequeued at M2) |
| `RequestRelease` | end → coordinator | end asks coordinator to apply `Red` and release the lane | `Out(W, RequestRelease)` |
| `Granted` | coordinator → end | permission for this end to request green (`RequestGreen`) | `LaneOut(Granted(W))` |
| `Revoke` | coordinator → end | give the lane back (`MAX_GREEN` expired) | `LaneOut(Revoke(W))` |
| `Light(Green)`, `Light(Red)` | coordinator → hardware | authoritative modeled light committed by M2, sent asynchronously to hardware | `LaneOut(Light(W, Green))` |
| `LightApplied(Green)`, `LightApplied(Red)` | coordinator → end | notify end that M2 committed the modeled light change | `LaneOut(LightApplied(W, Green))` |
| `CarEntered` | coordinator → end | notify end that M2 accepted an entry (`reported=True` decrements `waiting`, `False` preserves it) | `LaneOut(CarEntered(W))` (or `LaneOut(CarEntered(W, unreported))` if `reported=False`) |
| `Violation` | coordinator (internal) | M2 classified `Entered(d)` as a red-entry violation at the serialization point | `LaneOut(Violation(W))` |
| `AllRed` | coordinator → end | the alarm is latched: enter `Alarm` and stay red | `LaneOut(AllRed(W))` |
| `Alarm` | coordinator → siren | commit the siren command | `LaneOut(Alarm)` |
| `StartTimer(Cross, ms)` | coordinator → its cross timer | add a deadline `ms` from M2's modeled entry observation epoch `t_entry` (not shifted by logging/dispatch; one per car inside, FIFO) (D11) | `LaneOut(StartTimer(Cross, 20000))` |
| `StopTimer(Cross)` | coordinator → its cross timer | remove the oldest deadline (the car that left) | `LaneOut(StopTimer(Cross))` |
| `ClearTimer(Cross)` | coordinator → its cross timer | remove every deadline: the alarm has latched, and no car is waited for any more (T25, T26) | `LaneOut(ClearTimer(Cross))` |
| `Timeout(Cross)` | cross timer → coordinator | the oldest deadline passed: a car is late | `LaneIn(Timeout(Cross))` |
| `StartTimer(MaxGreen, ms)` | coordinator → its green timer | start `MAX_GREEN` from the P4 overlap epoch (later of `Light(d, Green)` and accepted competing `Request`, taken once the transition's lines are logged, §2.2) | `LaneOut(StartTimer(MaxGreen, 30000))` |
| `StopTimer(MaxGreen)` | coordinator → its green timer | stop it; nothing happens if it is not running | `LaneOut(StopTimer(MaxGreen))` |
| `Timeout(MaxGreen)` | green timer → coordinator | the other end has waited `MAX_GREEN` while applied green holds | `LaneIn(Timeout(MaxGreen))` |

Times in the log are in milliseconds, in real time (§2.2: `CROSS_TIMEOUT` = 20 000, `MAX_GREEN` = 30 000).

### 3.2 Main scenario with internal interactions (S1)

*Draft (Issue #1 contract, for Issue #2).* One car crosses from west to
east with the tunnel empty (J1). Note: `scenarios/s1_main.expected.txt`
remains at the v1 baseline until Issue #2 updates the code and expected logs.

```mermaid
sequenceDiagram
    actor Car as car
    participant HW as west hardware
    participant W as W (end)
    participant C as C (coordinator)
    participant HE as east hardware
    Note left of Car: t = 0 ms
    Car->>HW: arrive
    HW->>W: CarWaiting
    Note over W: T1
    W->>C: Request
    Note over C: T12 (holder = W)
    C->>W: Granted
    Note over W: T3
    W->>C: RequestGreen
    Note over C: T12a (light_W = Green)
    C->>HW: Light(Green)
    C->>W: LightApplied(Green)
    Note over W: T3b (Green)
    Car->>HW: enter
    HW->>C: Entered(W)
    Note over C: T13 (n = 1)
    C->>C: StartTimer(Cross, CROSS_TIMEOUT)
    C->>W: CarEntered
    Note over W: T6 (waiting = 1 -> 0)
    W->>C: RequestRelease
    Note over C: T17 (light_W = Red, holder = none)
    C->>C: StopTimer(MaxGreen)
    C->>HW: Light(Red)
    C->>W: LightApplied(Red)
    Note over W: T8a (Idle)
    Note left of Car: t ≈ CROSS (fake crossing time)
    Car->>HE: leave
    HE->>C: Exited(E)
    Note over C: T20, then T22 (n = 0, queue empty: Free)
    C->>C: StopTimer(Cross)
```
**Figure 4.** *Sequence diagram of the main scenario S1 under the Issue #1
contract. `W` asks for green (`RequestGreen`), `C` commits `Light(W, Green)`
and receives `Entered(W)`/`Exited(E)` directly, and `C` applies `Light(W, Red)`
before releasing `holder`.*

Illustrative Issue #2 log of S1, as it follows from Figure 4:

```text
In(W, CarWaiting)
Out(W, Request)
LaneIn(Request(W))
LaneOut(Granted(W))
Out(W, RequestGreen)
LaneIn(RequestGreen(W))
LaneOut(Light(W, Green))
LaneOut(LightApplied(W, Green))
LaneIn(Entered(W))
LaneOut(StartTimer(Cross, 20000))       # P5: CROSS_TIMEOUT
LaneOut(CarEntered(W))
Out(W, RequestRelease)
LaneOut(StopTimer(MaxGreen))
LaneOut(Light(W, Red))
LaneOut(LightApplied(W, Red))
LaneIn(Exited(E))
LaneOut(StopTimer(Cross))
```

### 3.3 State machines

Each machine is a decision function `step(state, message) -> (state, actions)`
with no I/O, threads or clock (D4). Every message with no transition in the
current state is ignored: it is logged, and nothing else happens (D5).

#### M1 – end controller (W, E)

*Draft (Issue #1 contract).* Variable: `waiting`, the number of cars at this
end's stop line that have not entered yet. Invariant: `waiting = 0` in `Idle`,
`waiting ≥ 1` in `Requesting`, `Activating`, and `Green`, and `waiting ≥ 0` in
`Releasing`.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Operating
    state Operating {
        [*] --> Idle
        Idle --> Requesting: T1 CarWaiting / waiting = 1, Request
        Requesting --> Requesting: T2 CarWaiting / waiting += 1
        Requesting --> Activating: T3 Granted / RequestGreen
        Activating --> Activating: T3a CarWaiting / waiting += 1
        Activating --> Green: T3b LightApplied(Green)
        Green --> Green: T4 CarWaiting / waiting += 1
        Green --> Green: T5 CarEntered(reported=True) [waiting > 1] / waiting -= 1
        Green --> Green: T5a CarEntered(reported=False)
        Green --> Releasing: T6 CarEntered(reported=True) [waiting = 1] / waiting = 0, RequestRelease
        Green --> Releasing: T7 Revoke / RequestRelease
        Releasing --> Releasing: T7a CarWaiting / waiting += 1
        Releasing --> Releasing: T7b CarEntered(reported=True) [waiting > 0] / waiting -= 1
        Releasing --> Releasing: T7c CarEntered(reported=False)
        Releasing --> Idle: T8a LightApplied(Red) [waiting = 0]
        Releasing --> Requesting: T8b LightApplied(Red) [waiting > 0] / Request
    }
    Operating --> Alarm: T11 AllRed
```
**Figure 5.** *State machine M1, of an end controller, under the Issue #1
contract. M1 no longer drives `Light(...)` or receives `Entered`/`Exited`
from hardware; `T8`–`T10` of v1 moved into M2. `Alarm` is latched (D10).*

**M1 delta vs. v1 baseline:**
- *Removed:* `T8`, `T9` (`Entered / Violation` moved to M2 `T26`); `T10` (`Exited / CarOut` moved to M2 `T14`/`T19`/`T20`); `Light(Green)`/`Light(Red)` outputs (M2 now owns applied lights).
- *Changed:* `T3` sends `RequestGreen` and enters `Activating`; `T5`/`T6` trigger on `CarEntered(reported=True)` from M2; `T6`/`T7` send `RequestRelease` and enter `Releasing`; `T11` (`AllRed`) enters `Alarm` with no `Light(Red)` output from M1.
- *Added:* `T3a`, `T5a` (unreported `sneaks` entry on green preserves `waiting`), `T3b`, `T7a`, `T7b`, `T7c` (unreported `sneaks` entry in `Releasing` preserves `waiting`), `T8a`, `T8b`.

Ignored / stale messages in M1 (D5):
- `Granted` outside `Requesting`: ignored.
- `Revoke` outside `Green` (e.g., in `Idle`, `Requesting`, `Activating`, or `Releasing` when M1 already requested release on `T6`): ignored.
- `LightApplied(Green)` outside `Activating`; `LightApplied(Red)` outside `Releasing`: ignored.
- `CarEntered` in `Idle`, `Requesting`, `Activating`: ignored.
- every message (`CarWaiting`, `Granted`, `Revoke`, `LightApplied`, `CarEntered`, `AllRed`) in `Alarm`: ignored.

#### M2 – lane coordinator

*Draft (Issue #1 contract).* Variables: `holder` (`W`, `E` or `none`),
`expected_exit` (`W`, `E` or `none`, the opposite end of the last holder while
`Draining`), `light_W`, `light_E` (`Red` or `Green`, initially `Red`), `n`
(cars inside, ≥ 0), and `queue` (waiting ends, FIFO, without repeats).
`Free` means `holder = none`, `n = 0`, `queue = []`, `light_W = light_E = Red`.
`Held.GrantPending` means `holder ≠ none`, `n = 0`, `light_W = light_E = Red`.
`Held.Active` means `holder ≠ none`, `light[holder] = Green`,
`light[other] = Red`, and every car inside entered at `holder`.
`Held.Closing` means `holder ≠ none` (closing holder after `T16` expiry),
`light_W = light_E = Red`, waiting for `M1[holder]`'s `RequestRelease` to
reconcile `waiting` and refresh its queue position. `Draining` means
`holder = none`, `n > 0`, `expected_exit = other(last_holder)`, and
`light_W = light_E = Red`.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Operating
    state Operating {
        state empty <<choice>>
        [*] --> Free
        Free --> Held.GrantPending: T12 Request(d) / holder = d, Granted(d)
        Held.GrantPending --> Held.Active: T12a RequestGreen(d) [d = holder] / light[d] = Green, Light(d, Green), LightApplied(d, Green), [if queue != []: StartTimer(MaxGreen)]
        Held.GrantPending --> Held.GrantPending: T12b Request(d) [d != holder, d not in queue] / append d to queue
        Held.Active --> Held.Active: T13 Entered(d, r) [d = holder] / n += 1, StartTimer(Cross), CarEntered(d, r)
        Held.Active --> Held.Active: T14 Exited(d) [d != holder, n > 0] / n -= 1, StopTimer(Cross)
        Held.Active --> Held.Active: T15 Request(d) [d != holder, queue empty] / queue = [d], StartTimer(MaxGreen)
        Held.Active --> Held.Closing: T16 Timeout(MaxGreen) / light[holder] = Red, Revoke(holder), Light(holder, Red), LightApplied(holder, Red)
        Held.Active --> Draining: T17 RequestRelease(d) [d = holder, n > 0] / StopTimer(MaxGreen), light[d] = Red, Light(d, Red), LightApplied(d, Red), expected_exit = other(d), holder = none
        Held.Active --> empty: T18 RequestRelease(d) [d = holder, n = 0] / StopTimer(MaxGreen), light[d] = Red, Light(d, Red), LightApplied(d, Red), holder = none
        Held.Closing --> Held.Closing: T16a Exited(d) [d != holder, n > 0] / n -= 1, StopTimer(Cross)
        Held.Closing --> Held.Closing: T16b Request(d) [d != holder, d not in queue] / append d to queue
        Held.Closing --> Draining: T17c RequestRelease(d) [d = holder, n > 0] / expected_exit = other(d), holder = none
        Held.Closing --> empty: T18c RequestRelease(d) [d = holder, n = 0] / holder = none
        Draining --> Draining: T19 Exited(d) [d = expected_exit, n > 1] / n -= 1, StopTimer(Cross)
        Draining --> empty: T20 Exited(d) [d = expected_exit, n = 1] / n = 0, expected_exit = none, StopTimer(Cross)
        Draining --> Draining: T21 Request(d) [d not in queue] / append d to queue
        empty --> Free: T22 [queue empty]
        empty --> Held.GrantPending: T23 [queue = d] / holder = d, queue = [], Granted(d)
        empty --> Held.GrantPending: T24 [queue = d, e] / holder = d, queue = [e], Granted(d)
    }
    Operating --> Alarm: T25 Timeout(Cross) / ClearTimer(Cross), StopTimer(MaxGreen), light_W = light_E = Red, Light(W, Red), Light(E, Red), AllRed(W), AllRed(E), Alarm
    Operating --> Alarm: T26 Entered(d, r) [light[d] = Red] / n += 1, Violation(d), ClearTimer(Cross), StopTimer(MaxGreen), light_W = light_E = Red, Light(W, Red), Light(E, Red), AllRed(W), AllRed(E), Alarm
```
**Figure 6.** *State machine M2, of the lane coordinator, under the Issue #1
contract. `empty` is a choice reached when the lane has no holder and `n = 0`.
`StartTimer(Cross)` and `StartTimer(MaxGreen)` stand for
`StartTimer(Cross, CROSS_TIMEOUT)` and `StartTimer(MaxGreen, MAX_GREEN)`.
`Alarm` is latched (D10) and freezes `n`.*

**M2 delta vs. v1 baseline:**
- *Split `Held`:* `Held.GrantPending` (`light[holder] = Red`, awaiting `RequestGreen`), `Held.Active` (`light[holder] = Green`), and `Held.Closing` (`light[holder] = Red` committed at `T16` expiry, awaiting `M1[holder]`'s `RequestRelease`).
- *Added:* `T12a`, `T12b`, `T16a`/`T16b`/`T17c`/`T18c` (closing-holder exit, request, and single-release completion).
- *Changed:* `T13`/`T14`/`T19`/`T20` consume `Entered(d, r)`/`Exited(d)` directly from `EndHardware` (`T19`/`T20` check `d = expected_exit`; `T13` sends `CarEntered(d, r)`); `T16` commits modeled red (`light[holder] = Red`, `Revoke(holder)`, `Light(holder, Red)`, `LightApplied(holder, Red)`) and enters `Held.Closing`; `T17`/`T18` apply `Light(d, Red)` + `LightApplied(d, Red)` **before** clearing `holder = none`; `T24` enters `Held.GrantPending` without starting `MaxGreen` (moved to `T12a`); `T25`/`T26` clear `Cross`, stop `MaxGreen`, apply both reds, latch `Alarm`, and sound `Alarm` in one atomic transition (`T26` counts the violating entry once in `n += 1` and `Alarm` freezes `n`).

Notes:
- `MAX_GREEN` starts only when **applied green (`light[holder] = Green`) and an accepted competing `Request` both hold** (`T12a` when `queue` is non-empty, or `T15` when `LaneIn(Request(other))` is accepted in `Held.Active`).
- `Revoke(holder)` precedes `LightApplied(holder, Red)` on M2→M1 FIFO, so `M1[holder]` processes `Revoke` (`T7`, sending `RequestRelease`) before `LightApplied(Red)` (`T8b`, refreshing its `Request`). If `M1[holder]` already released via `T6`, it ignores `Revoke` (`D5`) and `T17c`/`T18c` handles the single `RequestRelease` once; any duplicate/late `RequestRelease` after `holder` is cleared is ignored.
- In `T18`/`T18c`, `n = 0` at a release happens after a `Revoke` when every car that entered under the green has already left, or when no car entered (e.g. a stalled car, S8), or if a normal `RequestRelease` arrives after the last exit already drained.
- `T25` and `T26` clear every pending cross deadline (`ClearTimer(Cross)`), stop `MaxGreen`, apply both reds, latch `Alarm`, and send `Alarm` without waiting for acknowledgments. Occupancy `n` is frozen in `Alarm`.

Ignored / stale messages in M2 (D5):
- `Request(d)` from `holder` (in `GrantPending`, `Active`, or `Closing`), or from an end already in `queue`.
- `RequestGreen(d)` outside `Held.GrantPending`, or from `d != holder`: ignored (in particular, an in-flight `RequestGreen` arriving after `Alarm` latches — S13/S14 — cannot take effect).
- `RequestRelease(d)` outside `Held.Active` and `Held.Closing`, or from `d != holder`: ignored (prevents duplicate/late release).
- `Exited(d)` with `n = 0` (ghost exit, excluded in §2.4), in `Held.Active`/`Held.Closing` with `d = holder`, or in `Draining` with `d != expected_exit`.
- `Timeout(MaxGreen)` outside `Held.Active`: ignored.
- every message (`Request`, `RequestGreen`, `RequestRelease`, `Entered`, `Exited`, `Timeout(Cross)`, `Timeout(MaxGreen)`) in `Alarm`: ignored (leaving `n` frozen).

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
    end_controller --> messages & inbox & run_context
    lane_coordinator --> messages & inbox & run_context & times & hardware
    hardware --> messages & inbox & run_context
    system --> times & run_context
    runner["tests/scenario_runner"] --> system
```
**Figure 7.** *Module dependencies (an arrow means "imports").
`lane_coordinator` imports `hardware` only for the type of the hardware's
inbox (Issue #2).*

**Implementation choices.**
- **Timers.** The cross timer (one deadline per car, FIFO, D11) and the green
  timer are kept by the coordinator's thread, not by separate threads. Before
  dequeuing an inbox message, the coordinator checks the monotonic clock: if
  `now >= next_due` (deadline wins a simultaneous M2 observation), it processes
  **one due timer at a time** (with `Cross` taking precedence over `MaxGreen`
  if both are due) and re-evaluates pending timers after each `step`
  transition (never pre-collecting expired timers, so `T25` stops `MaxGreen`
  immediately). Otherwise the thread blocks on its inbox for at most the time
  to the next deadline; **immediately after waking from a blocking receive**
  (before accepting or logging the received message), it **rechecks the
  monotonic clock**: if `now >= next_due`, it **retains the received message**
  in a local pending slot while resolving due timers one at a time, and only
  accepts/logs the retained message if M2 is still `Operating` (or logs/ignores
  it in `Alarm`). The cross timer's epoch is M2's entry observation
  (`t_entry`), before logging or dispatch; the green timer's epoch
  (`t_overlap`) is read once the transition's lines are logged (§2.2).
- **`step` of M2 takes the times** as a third, constant argument, so that
  `StartTimer` carries its duration while the function stays pure.
- **Logging (D9).** A thread logs all the outputs of a transition, then
  dispatches them. The ends log `CarWaiting` as `In`; the coordinator logs
  `Entered`, `Exited`, `Request`, `RequestGreen` (receipt at the serialization
  point), and timeouts as `LaneIn`, and its outputs (`Violation`, `Light`,
  `LightApplied`, `CarEntered`, `Granted`, `Revoke`, `AllRed`, `Alarm`, timer
  commands) as `LaneOut`.
- **Failures.** A thread that raises (including `queue.Full` on `PUT_TIMEOUT`)
  records the error in the run context, which sets the stop flag; the error is
  re-raised, and the test fails loudly with it. D9 log commitment does not
  prove downstream delivery when a dispatch fails.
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
| D8 | *draft* An end requests release (`RequestRelease`) as soon as no car is waiting at it (T6), not only on `Revoke`; M2 applies `Red` before releasing `holder` | an idle end never holds the lane; `MAX_GREEN` only matters under continuous traffic |
| D9 | *draft* `CarWaiting` is logged by the receiving end (`In`), `Entered`/`Exited`/timeouts by M2 (`LaneIn`), `Request` and `RequestGreen` by both sender (`Out`) and M2 receipt (`LaneIn`), and all other component-to-component messages once by the sender (`Out`/`LaneOut`). A transition's outputs are logged before dispatch | the actual log follows causality at the serialization point, distinguishes log commitment from dispatch, anchors P4 at M2's accepted `Request`, and proves M2 receipt of ignored `RequestGreen` |
| D10 | *draft* The alarm is latched: M2 clears every crossing deadline (`ClearTimer(Cross)`), stops `MAX_GREEN`, applies both reds (`Light(W, Red)`, `Light(E, Red)`, `AllRed(W)`, `AllRed(E)`), latches `Alarm`, and commits `LaneOut(Alarm)` in one atomic transition without waiting for acknowledgments; every later event is ignored until restart (recovery excluded, §2.4) | smallest safe model; no post-fault activation can take effect (P7) |
| D11 | *draft* `CROSS_TIMEOUT` follows the oldest car inside: one deadline per car, kept FIFO by the cross timer (`StartTimer(Cross)` per entry, `StopTimer(Cross)` per exit, `ClearTimer(Cross)` when the alarm latches) | single lane with no overtaking means cars leave in the order they entered; the decision function stays clock-free and the log deterministic |
| D12 | *draft* Red-entry `Violation` is observed at the M2 serialization point (`Entered(d)` when `light[d] = Red`); M2 owns the alarm and both applied lights | one serialization point eliminates races between grant activation and red-entry/alarm (P2, P6, P7) |
| D13 | *draft* The lane is granted only when it is empty (`n = 0`), even to the end the cars inside came from | one simple rule makes P2 hold and keeps M2 small (no "same direction" case) |
| D14 | *draft* `Granted` gives M1 permission to request green (`RequestGreen`), and M2 checks authority, `n = 0`, and `Operating` before committing `Light(d, Green)`; `MAX_GREEN` starts only when applied green and a competing request both hold | prevents stale in-flight grants from turning a light green after an alarm or while occupied (P2, P4, P7) |
