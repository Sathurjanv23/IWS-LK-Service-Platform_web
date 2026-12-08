"""Typed entity identifier value object."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EntityId:
    value: str

    def __post_init__(self) -> None:
        cleaned = (self.value or "").strip()
        if not cleaned:
            raise ValueError("EntityId cannot be empty")
        object.__setattr__(self, "value", cleaned)

    def __str__(self) -> str:
        return self.value
