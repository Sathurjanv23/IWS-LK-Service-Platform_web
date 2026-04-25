from pydantic import BaseModel
from typing import Optional, Union


class TaskSchema(BaseModel):
    title: str
    description: str
    category: str

    # flexible budget (frontend sometimes string அனுப்பும்)
    budget: Union[float, str]

    # optional fields (empty வந்தாலும் error வரக்கூடாது)
    urgency: Optional[str] = "MEDIUM"
    district: Optional[str] = ""
    town: Optional[str] = ""
    contact_number: Optional[str] = ""
    address: Optional[str] = ""

    # auto-filled from backend user
    client_name: Optional[str] = ""
    client_email: Optional[str] = ""
    client_phone: Optional[str] = ""

    # default status
    status: Optional[str] = "OPEN"