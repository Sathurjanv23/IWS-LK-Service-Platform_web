"""Repository contracts for Tasks and Applications persistence."""

from typing import Any, Dict, Optional, Protocol

from app.shared.pagination import PageRequest, PageResult


class TaskRepository(Protocol):
    def get_by_id(self, task_id: str) -> Optional[Dict[str, Any]]: ...
    def list_available(
        self,
        *,
        category: Optional[str] = None,
        district: Optional[str] = None,
        urgency: Optional[str] = None,
        search: Optional[str] = None,
        page: PageRequest = PageRequest(),
    ) -> PageResult[Dict[str, Any]]: ...
    def create(self, doc: Dict[str, Any]) -> Dict[str, Any]: ...
    def conditional_status_update(
        self,
        task_id: str,
        *,
        expected_status: str,
        new_status: str,
        extra_fields: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]: ...


class ApplicationRepository(Protocol):
    def get_by_id(self, application_id: str) -> Optional[Dict[str, Any]]: ...
    def create(self, doc: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_by_task(self, task_id: str) -> list[Dict[str, Any]]: ...
