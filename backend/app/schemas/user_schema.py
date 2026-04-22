from pydantic import BaseModel, EmailStr

class RegisterSchema(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    role: str
    district: str
    town: str
    password: str

class LoginSchema(BaseModel):
    email: EmailStr
    password: str