"""Schema for fields extracted from public customer conversations."""

import re
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NOT_MENTIONED = "not_mentioned"
PROMPT_VERSION = "v3"


class SourceType(str, Enum):
    PLAY_STORE = "play_store"
    APP_STORE = "app_store"
    REDDIT = "reddit"
    YOUTUBE = "youtube"
    EARNINGS_CALL = "earnings_call"
    TRUSTPILOT = "trustpilot"
    FORUM = "forum"
    SHAREHOLDER_LETTER = "shareholder_letter"
    OTHER = "other"


class ServiceCategory(str, Enum):
    DEEP_CLEAN = "deep_clean"
    AC_SERVICE = "ac_service"
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    SALON = "salon"
    APPLIANCE_REPAIR = "appliance_repair"
    PAINTING = "painting"
    PEST_CONTROL = "pest_control"
    OTHER = "other"
    UNKNOWN = "unknown"


class AlternativeUsed(str, Enum):
    LOCAL_PROVIDER = "local_provider"
    NEIGHBOUR_FAMILY = "neighbour_family"
    WHATSAPP_GROUP = "whatsapp_group"
    OTHER_APP = "other_app"
    DIY = "diy"
    NONE = "none"
    NOT_MENTIONED = NOT_MENTIONED


class Rebooked(str, Enum):
    YES = "yes"
    NO = "no"
    UNCLEAR = "unclear"


class HouseholdType(str, Enum):
    LIVING_ALONE = "living_alone"
    FAMILY = "family"
    COUPLE = "couple"
    ELDERLY_HOUSEHOLD = "elderly_household"
    TENANT = "tenant"
    OWNER = "owner"
    NOT_MENTIONED = NOT_MENTIONED


class DiscoveryChannel(str, Enum):
    FRIEND_FAMILY = "friend_family"
    GOOGLE_SEARCH = "google_search"
    SOCIAL_MEDIA = "social_media"
    APP_STORE = "app_store"
    AD = "ad"
    SOCIETY_GROUP = "society_group"
    OTHER = "other"
    NOT_MENTIONED = NOT_MENTIONED


class NeedTiming(str, Enum):
    PLANNED_ROUTINE = "planned_routine"
    REACTIVE_BREAKDOWN = "reactive_breakdown"
    EVENT_DRIVEN = "event_driven"
    SEASONAL = "seasonal"
    NOT_MENTIONED = NOT_MENTIONED


class RebookEvidence(str, Enum):
    EXPLICIT_YES = "explicit_yes"
    EXPLICIT_NO = "explicit_no"
    IMPLIED_LOYAL = "implied_loyal"
    IMPLIED_CHURN = "implied_churn"
    NONE = "none"


def as_enum(enum_cls: type[Enum], value: Any) -> Any:
    """Convert an exact enum value string to its enum member."""
    if isinstance(value, enum_cls):
        return value
    if isinstance(value, str):
        try:
            return enum_cls(value)
        except ValueError as exc:
            allowed = ", ".join(item.value for item in enum_cls)
            raise ValueError(f"must be one of: {allowed}") from exc
    return value


class ExtractedItem(BaseModel):
    """One conversation labelled against the discovery schema."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)

    source_type: SourceType
    category: ServiceCategory
    city: str = NOT_MENTIONED
    star_rating: Optional[int] = Field(default=None, ge=1, le=5)
    need_trigger: str = NOT_MENTIONED
    post_service_expectation: str = NOT_MENTIONED
    alternative_used: AlternativeUsed = AlternativeUsed.NOT_MENTIONED
    rebooked: Rebooked = Rebooked.UNCLEAR
    reason_rebooked_or_not: str = NOT_MENTIONED
    unmet_need: str = NOT_MENTIONED
    household_type: HouseholdType = HouseholdType.NOT_MENTIONED
    discovery_channel: DiscoveryChannel = DiscoveryChannel.NOT_MENTIONED
    need_timing: NeedTiming = NeedTiming.NOT_MENTIONED
    rebook_evidence: RebookEvidence = RebookEvidence.NONE
    unmet_need_type: str = NOT_MENTIONED
    is_about_service_booking: bool
    evidence_quote: str = ""

    @field_validator("source_type", mode="before")
    @classmethod
    def coerce_source_type(cls, value: Any) -> Any:
        """Validate source_type against exact enum values."""
        return as_enum(SourceType, value)

    @field_validator("category", mode="before")
    @classmethod
    def coerce_category(cls, value: Any) -> Any:
        """Validate category against exact enum values."""
        return as_enum(ServiceCategory, value)

    @field_validator("alternative_used", mode="before")
    @classmethod
    def coerce_alternative_used(cls, value: Any) -> Any:
        """Validate alternative_used against exact enum values."""
        return as_enum(AlternativeUsed, value)

    @field_validator("rebooked", mode="before")
    @classmethod
    def coerce_rebooked(cls, value: Any) -> Any:
        """Validate rebooked against exact enum values."""
        return as_enum(Rebooked, value)

    @field_validator("household_type", mode="before")
    @classmethod
    def coerce_household_type(cls, value: Any) -> Any:
        """Validate household_type against exact enum values."""
        return as_enum(HouseholdType, value)

    @field_validator("discovery_channel", mode="before")
    @classmethod
    def coerce_discovery_channel(cls, value: Any) -> Any:
        """Validate discovery_channel against exact enum values."""
        return as_enum(DiscoveryChannel, value)

    @field_validator("need_timing", mode="before")
    @classmethod
    def coerce_need_timing(cls, value: Any) -> Any:
        """Validate need_timing against exact enum values."""
        return as_enum(NeedTiming, value)

    @field_validator("rebook_evidence", mode="before")
    @classmethod
    def coerce_rebook_evidence(cls, value: Any) -> Any:
        """Validate rebook_evidence against exact enum values."""
        return as_enum(RebookEvidence, value)

    @field_validator(
        "city",
        "need_trigger",
        "post_service_expectation",
        "reason_rebooked_or_not",
        "unmet_need",
        "unmet_need_type",
    )
    @classmethod
    def require_non_blank(cls, value: str) -> str:
        """Reject blank text; unsupported fields use 'not_mentioned'."""
        if not value:
            raise ValueError("must not be blank; use 'not_mentioned'")
        return value

    @field_validator("unmet_need_type")
    @classmethod
    def validate_unmet_need_type(cls, value: str) -> str:
        """Require a short snake_case tag or 'not_mentioned'."""
        if value == NOT_MENTIONED:
            return value
        if len(value) > 40 or not re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", value):
            raise ValueError("must be a short snake_case tag or 'not_mentioned'")
        return value

    @field_validator("evidence_quote")
    @classmethod
    def limit_quote_words(cls, value: str) -> str:
        """Require a quote under 25 words, or blank when irrelevant."""
        if len(value.split()) >= 25:
            raise ValueError("evidence_quote must be under 25 words")
        return value

    @model_validator(mode="after")
    def validate_consistency(self) -> "ExtractedItem":
        """Enforce rebooking evidence and irrelevant-item fallbacks."""
        if self.rebooked is Rebooked.YES and self.rebook_evidence not in {
            RebookEvidence.EXPLICIT_YES,
            RebookEvidence.IMPLIED_LOYAL,
        }:
            raise ValueError("rebooked=yes requires explicit_yes or implied_loyal")
        if self.rebooked is Rebooked.NO and self.rebook_evidence not in {
            RebookEvidence.EXPLICIT_NO,
            RebookEvidence.IMPLIED_CHURN,
        }:
            raise ValueError("rebooked=no requires explicit_no or implied_churn")
        if self.rebooked is Rebooked.UNCLEAR and self.rebook_evidence is not RebookEvidence.NONE:
            raise ValueError("rebooked=unclear requires rebook_evidence=none")
        if not self.is_about_service_booking:
            fallbacks = {
                "category": ServiceCategory.UNKNOWN,
                "city": NOT_MENTIONED,
                "need_trigger": NOT_MENTIONED,
                "post_service_expectation": NOT_MENTIONED,
                "alternative_used": AlternativeUsed.NOT_MENTIONED,
                "rebooked": Rebooked.UNCLEAR,
                "reason_rebooked_or_not": NOT_MENTIONED,
                "unmet_need": NOT_MENTIONED,
                "household_type": HouseholdType.NOT_MENTIONED,
                "discovery_channel": DiscoveryChannel.NOT_MENTIONED,
                "need_timing": NeedTiming.NOT_MENTIONED,
                "rebook_evidence": RebookEvidence.NONE,
                "unmet_need_type": NOT_MENTIONED,
            }
            for field, expected in fallbacks.items():
                if getattr(self, field) != expected:
                    raise ValueError(
                        f"{field} must be "
                        f"{expected.value if isinstance(expected, Enum) else expected} "
                        "when is_about_service_booking=false"
                    )
            if self.evidence_quote:
                raise ValueError("evidence_quote must be blank when is_about_service_booking=false")
        return self


def export_json_schema() -> dict:
    """Return the JSON Schema representation of ExtractedItem."""
    return ExtractedItem.model_json_schema()
