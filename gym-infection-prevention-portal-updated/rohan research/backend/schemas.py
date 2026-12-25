from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    participant_id: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    participant_id: str


class AssessmentSubmission(BaseModel):
    submitted: bool


class AssessmentScore(BaseModel):
    score: float = Field(ge=0, description="Assessment score entered by an administrator")
