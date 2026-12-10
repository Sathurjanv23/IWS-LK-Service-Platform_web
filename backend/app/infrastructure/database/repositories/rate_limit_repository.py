"""MongoDB adapter for distributed atomic fixed-window auth rate limiting."""

from datetime import datetime, timezone

from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.rate_limit import RateLimitDecision


class MongoAuthRateLimiter:
    """Atomic multi-worker rate limiter backed by ``auth_rate_limits``."""

    def __init__(self, db: Database) -> None:
        self._col = db["auth_rate_limits"]

    def consume(
        self,
        bucket_prefix: str,
        *,
        scope: str,
        max_attempts: int,
        window_seconds: int,
        now: datetime,
    ) -> RateLimitDecision:
        ref = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)
        epoch_ts = int(ref.timestamp())
        window_epoch = epoch_ts // window_seconds
        window_end_ts = (window_epoch + 1) * window_seconds
        full_bucket_key = f"{bucket_prefix}:{window_epoch}"

        ref_naive = ref.replace(tzinfo=None)
        exp_naive = datetime.fromtimestamp(window_end_ts + 5, tz=timezone.utc).replace(tzinfo=None)

        doc = None
        for attempt in range(2):
            try:
                doc = self._col.find_one_and_update(
                    {"bucket_key": full_bucket_key},
                    {
                        "$inc": {"count": 1},
                        "$setOnInsert": {
                            "bucket_key": full_bucket_key,
                            "scope": scope,
                            "window_seconds": window_seconds,
                            "created_at": ref_naive,
                            "expires_at": exp_naive,
                        },
                    },
                    upsert=True,
                    return_document=ReturnDocument.AFTER,
                )
                break
            except DuplicateKeyError:
                if attempt == 1:
                    raise
            except PyMongoError as exc:
                raise translate_mongo_error(exc) from exc

        count = int((doc or {}).get("count", 1))
        retry_after = max(1, window_end_ts - epoch_ts)
        return RateLimitDecision(
            allowed=count <= max_attempts,
            current_count=count,
            remaining=max(0, max_attempts - count),
            retry_after_seconds=retry_after,
        )

    def reset_scope(self, bucket_prefix: str) -> int:
        try:
            res = self._col.delete_many({"bucket_key": {"$regex": f"^{bucket_prefix}:"}})
            return int(getattr(res, "deleted_count", 0))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
