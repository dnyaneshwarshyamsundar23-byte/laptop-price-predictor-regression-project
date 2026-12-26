import base64
import binascii

from pydantic import BaseModel, EmailStr, Field, field_validator


class ParticipantConsent(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    consent_accepted: bool
    signature_data: str = Field(min_length=40, max_length=200000)

    @field_validator("signature_data")
    @classmethod
    def validate_signature_data(cls, value: str) -> str:
        prefix = "data:image/png;base64,"
        if not value.startswith(prefix):
            raise ValueError("A PNG digital signature is required.")
        try:
            signature_bytes = base64.b64decode(value[len(prefix):], validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError("The digital signature image is invalid.") from error
        if not signature_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("The digital signature must be a PNG image.")
        return value


class SignupRequest(ParticipantConsent):
    pass


class ConsentAcceptanceRequest(ParticipantConsent):
    pass


class ParticipantLoginRequest(BaseModel):
    email: EmailStr


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class NativeAssessmentSubmission(BaseModel):
    section_b_answers: dict[str, str]
    section_c_answers: dict[str, str]
    demographics: dict[str, str | list[str]] | None = None


class AssessmentScore(BaseModel):
    score: int = Field(
        ge=0,
        le=150,
        description="Section score entered by an administrator",
    )


class ParticipantDeletionRequest(BaseModel):
    email_confirmation: str = Field(min_length=1, max_length=255)
