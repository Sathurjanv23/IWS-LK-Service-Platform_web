from pydantic import BaseModel

class TaskSchema(BaseModel):
    title: str
    description: str
    category: str
    budget: float
    urgency: str
    district: str
    town: str
    contact_number: str