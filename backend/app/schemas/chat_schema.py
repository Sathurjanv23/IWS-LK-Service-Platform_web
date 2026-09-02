"""Pydantic schemas for Chat-related requests."""

from pydantic import BaseModel, field_validator


class SendMessageSchema(BaseModel):
    task_id: str
    receiver_id: str
    text: str

    @field_validator("text")
    @classmethod
    def text_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message text cannot be empty")
        if len(v) > 2000:
            raise ValueError("Message must not exceed 2000 characters")
        return v


class ChatBotSchema(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def message_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message cannot be empty")
        if len(v) > 1000:
            raise ValueError("Message must not exceed 1000 characters")
        return v
