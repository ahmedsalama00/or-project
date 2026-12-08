from typing import Literal, Optional, Union
from pydantic import BaseModel, Field, model_validator

TemplateName = Literal["maximize_profit_v1", "unknown"]
LanguageCode = Literal["ar", "en"]
FieldSource = Literal["user", "uploaded_file", "assumption"]
ScalarValue = Union[str, int, float, bool, list[str], dict[str, Union[str, int, float]]]


class ExtractedField(BaseModel):
    value: Optional[ScalarValue] = None
    unit: Optional[str] = None
    source: FieldSource = "user"
    confirmed: bool = False

    @model_validator(mode="after")
    def validate_assumption_and_value(self) -> "ExtractedField":
        if self.source == "assumption":
            self.confirmed = False
        if self.value is None:
            self.confirmed = False
        return self


class ClarificationQuestion(BaseModel):
    field: str = Field(..., min_length=1)
    question_ar: str = Field(..., min_length=1)
    question_en: str = Field(..., min_length=1)


class ExtractionResult(BaseModel):
    template: TemplateName = "unknown"
    language: LanguageCode = "en"
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list)
    requires_user_confirmation: bool = True

    @model_validator(mode="after")
    def enforce_confirmation_and_dedup(self) -> "ExtractionResult":
        self.requires_user_confirmation = True
        self.missing_fields = list(dict.fromkeys(self.missing_fields))
        return self