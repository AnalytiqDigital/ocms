"""Settings workspace request and response schemas."""

from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.schemas.assessment import FeedbackQuestion


class SystemSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_name: str = Field(min_length=2, max_length=200)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=50)
    feedback_link_expire_hours: int = Field(ge=1, le=720)
    feedback_default_instructions: str = Field(max_length=2000)
    feedback_default_questions: list[FeedbackQuestion] = Field(
        min_length=1, max_length=50
    )

    @field_validator("organization_name", "feedback_default_instructions")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("contact_email", mode="before")
    @classmethod
    def clean_contact_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("contact_phone", mode="before")
    @classmethod
    def clean_contact_phone(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @model_validator(mode="after")
    def validate_questions(self) -> "SystemSettingsUpdate":
        identifiers = [question.id for question in self.feedback_default_questions]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Feedback question identifiers must be unique.")
        if len(self.organization_name) < 2:
            raise ValueError("Organization name must contain at least two characters.")
        return self


class SystemSettingsRead(BaseModel):
    organization_name: str
    contact_email: EmailStr | None
    contact_phone: str | None
    business_timezone: str
    feedback_link_expire_hours: int
    feedback_default_instructions: str
    feedback_default_questions: list[FeedbackQuestion]
    updated_at: datetime | None


class SMTPStatusRead(BaseModel):
    configured: bool
    host: str | None
    port: int
    sender_email: EmailStr | None
    security: str
    missing_variables: list[str]


class SMTPTestEmailInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient: EmailStr


class SMTPTestEmailResult(BaseModel):
    message: str
