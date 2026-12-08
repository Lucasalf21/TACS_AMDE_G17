"""Starts and stops the whole system (AGENTS.md, Architecture).

`start` creates every inbox and thread, the fake hardware included, and gives
each component its queues. It is given every time and the hardware's
settings, and knows nothing of the scenario.
"""

import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass

from tunnel.end_controller import EndController
from tunnel.hardware import Arrive, CarFault, EndHardware, HardwareConfig, HardwareInput, Siren
from tunnel.inbox import new_inbox, send
from tunnel.lane_coordinator import LaneCoordinator
from tunnel.messages import End, EndInput, LaneInput, SirenCommand
from tunnel.run_context import RunContext
from tunnel.times import Times

JOIN_TIMEOUT = 2.0
"""Seconds, real: how long `stop` waits for each thread to end."""


@dataclass
class System:
    context: RunContext
    hardware: dict[End, "queue.Queue[HardwareInput]"]
    threads: list[threading.Thread]

    def arrive(self, end: End, car: int, fault: CarFault | None = None) -> None:
        """A car reaches the stop line at `end` (the environment's only input)."""
        send(self.hardware[end], Arrive(car, fault))

    def stop(self) -> None:
        """Set the stop flag and join every thread; fails if one does not end."""
        self.context.stop.set()
        for thread in self.threads:
            thread.join(JOIN_TIMEOUT)
        alive = [thread.name for thread in self.threads if thread.is_alive()]
        if alive:
            raise RuntimeError(f"threads still running after stop: {alive}")


def _guarded(context: RunContext, name: str, run: Callable[[], None]) -> threading.Thread:
    """A thread that records its failure in the run context (stopping the run)
    and then re-raises it, so that no exception is lost."""

    def body() -> None:
        try:
            run()
        except Exception as error:
            context.fail(name, error)
            raise

    return threading.Thread(target=body, name=name, daemon=True)


def start(times: Times, config: HardwareConfig, context: RunContext) -> System:
    # Implements: SPEC.md 3.1 (Figure 3: one thread and one bounded inbox per object), D4, D6
    lane_inbox: queue.Queue[LaneInput] = new_inbox()
    end_inboxes: dict[End, queue.Queue[EndInput]] = {end: new_inbox() for end in End}
    hardware_inboxes: dict[End, queue.Queue[HardwareInput]] = {end: new_inbox() for end in End}
    siren_inbox: queue.Queue[SirenCommand] = new_inbox()

    coordinator = LaneCoordinator(
        times,
        lane_inbox,
        end_inboxes,
        hardware_inboxes,
        siren_inbox,
        context,
    )
    siren = Siren(siren_inbox, context)
    ends = {
        end: EndController(end, end_inboxes[end], hardware_inboxes[end], lane_inbox, context)
        for end in End
    }
    hardware = {
        end: EndHardware(
            config,
            hardware_inboxes[end],
            end_inboxes[end],
            lane_inbox,
            end,
            context,
        )
        for end in End
    }
    hardware[End.W].connect(hardware_inboxes[End.E])
    hardware[End.E].connect(hardware_inboxes[End.W])

    threads = [_guarded(context, "coordinator", coordinator.run)]
    threads += [_guarded(context, f"end-{end}", ends[end].run) for end in End]
    threads += [_guarded(context, f"hardware-{end}", hardware[end].run) for end in End]
    threads.append(_guarded(context, "siren", siren.run))
    for thread in threads:
        thread.start()
    return System(context, hardware_inboxes, threads)
