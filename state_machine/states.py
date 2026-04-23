"""
State machine for the Human-in-the-Loop multi-agent debugging workflow.

States:
    IDLE            -> System is waiting for user input
    ANALYZING       -> Agents are processing the input
    WAITING_FOR_APPROVAL -> Analysis complete, awaiting human decision
    APPROVED        -> Human approved the fix
    REJECTED        -> Human rejected the fix
    MODIFIED        -> Human modified the fix manually
    RE_ANALYZING    -> Re-running agents after rejection with feedback
    COMPLETED       -> Final state, output saved
    ERROR           -> An error occurred during processing
"""

from __future__ import annotations

import enum
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


class State(str, enum.Enum):
    """All possible workflow states."""
    IDLE = "IDLE"
    ANALYZING = "ANALYZING"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"
    RE_ANALYZING = "RE_ANALYZING"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


# ---------------------------------------------------------------------------
# Valid transitions
# ---------------------------------------------------------------------------

VALID_TRANSITIONS: dict[State, list[State]] = {
    State.IDLE: [State.ANALYZING],
    State.ANALYZING: [State.WAITING_FOR_APPROVAL, State.ERROR],
    State.WAITING_FOR_APPROVAL: [State.APPROVED, State.REJECTED, State.MODIFIED],
    State.APPROVED: [State.COMPLETED],
    State.REJECTED: [State.RE_ANALYZING],
    State.MODIFIED: [State.COMPLETED],
    State.RE_ANALYZING: [State.WAITING_FOR_APPROVAL, State.ERROR],
    State.COMPLETED: [State.IDLE],
    State.ERROR: [State.IDLE, State.ANALYZING],
}


@dataclass
class Transition:
    """Record of a single state transition."""
    from_state: State
    to_state: State
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


class InvalidTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    pass


class StateMachine:
    """
    A simple finite-state machine that enforces the debugging workflow
    transitions and keeps history for auditability.
    """

    def __init__(self) -> None:
        self._state: State = State.IDLE
        self._history: list[Transition] = []
        self._listeners: list[Callable[[Transition], None]] = []

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def state(self) -> State:
        return self._state

    @property
    def history(self) -> list[Transition]:
        return list(self._history)

    # ------------------------------------------------------------------
    # Core API
    # ------------------------------------------------------------------

    def transition_to(self, new_state: State, metadata: dict[str, Any] | None = None) -> Transition:
        """
        Attempt to transition to *new_state*.

        Raises InvalidTransitionError if the transition is not allowed.
        """
        allowed = VALID_TRANSITIONS.get(self._state, [])
        if new_state not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition from {self._state.value} to {new_state.value}. "
                f"Allowed: {[s.value for s in allowed]}"
            )

        transition = Transition(
            from_state=self._state,
            to_state=new_state,
            metadata=metadata or {},
        )
        self._state = new_state
        self._history.append(transition)

        # Notify listeners
        for listener in self._listeners:
            listener(transition)

        return transition

    def reset(self) -> None:
        """Reset the machine back to IDLE; keeps history."""
        self._state = State.IDLE

    def add_listener(self, callback: Callable[[Transition], None]) -> None:
        """Register a callback that fires on every transition."""
        self._listeners.append(callback)

    def can_transition_to(self, new_state: State) -> bool:
        """Check whether a transition to *new_state* is currently valid."""
        return new_state in VALID_TRANSITIONS.get(self._state, [])

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def is_terminal(self) -> bool:
        return self._state in (State.COMPLETED, State.ERROR)

    def is_waiting(self) -> bool:
        return self._state == State.WAITING_FOR_APPROVAL

    def __repr__(self) -> str:
        return f"StateMachine(state={self._state.value}, transitions={len(self._history)})"
