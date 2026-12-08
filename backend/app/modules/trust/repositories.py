"""Repository contracts for Reviews & Trust persistence."""

from typing import Any, Dict, List, Protocol


class ReviewRepository(Protocol):
    def create(self, doc: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_for_reviewee(self, reviewee_id: str) -> List[Dict[str, Any]]: ...
