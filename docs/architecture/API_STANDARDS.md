# Enterprise API Standards & Compatibility Policy

- **Base Prefix for New/Versioned APIs:** `/api/v1/...` (legacy routes preserved until clients migrate).
- **Pagination:** `page >= 1`, `1 <= page_size <= 100` (`MAX_PAGE_SIZE = 100`), returning `PaginatedResponse(items, meta)` for versioned list endpoints.
- **Timestamps & Currency:** UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`), numeric LKR amounts with explicit `_lkr` suffix.
- **Error Format:** RFC-9457 Problem Details (`application/problem+json`) with `type`, `title`, `status`, `code`, `detail`, `trace_id` on `/api/v1` and domain errors.
- **Security Serialization:** Pydantic `ConfigDict(extra="ignore")` on output DTOs (`SafeUserResponse`) ensures `password`, `otp_hash`, `reset_token`, and internal security flags are never serialized.
