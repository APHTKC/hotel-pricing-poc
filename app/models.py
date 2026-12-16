from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, PositiveInt, computed_field, model_validator


class ScrapeStatus(StrEnum):
    LIVE = "live"
    DEMO = "demo"
    UNAVAILABLE = "unavailable"


class TaxInclusion(StrEnum):
    INCLUDED = "included"
    EXCLUDED = "excluded"
    UNKNOWN = "unknown"


class Hotel(BaseModel):
    id: str
    name: str
    short_name: str
    city: str
    district: str | None = None
    country: str
    currency: str = "TWD"
    timezone: str = "Asia/Taipei"
    booking_url: str
    adapter: str
    enabled: bool = True
    market_scope: Literal["core", "supplemental"] = "core"
    collection_frequency: Literal["daily", "weekly"] = "daily"
    extra_event_id: str | None = None
    extra_lead_day: PositiveInt | None = None
    recheck_lead_days: tuple[PositiveInt, ...] = ()
    priority_track: bool = False


class RateObservation(BaseModel):
    schema_version: str = "1.3"
    observation_id: str
    run_id: str | None = None
    scheduled_for: datetime | None = None
    queried_at: datetime
    check_in: date
    check_out: date
    lead_days: int
    nights: int = 1
    rooms: int = 1
    adults: int = 2
    children: int = 0
    hotel_id: str
    hotel_name: str
    city: str = "Taipei"
    district: str | None = None
    room_type_code: str | None = None
    room_type_name: str
    room_size_sqm: Decimal | None = None
    rate_plan_code: str | None = None
    rate_plan_name: str
    breakfast_included: bool | None = None
    cancellation_policy: str | None = None
    price_before_tax: Decimal | None = None
    service_charge: Decimal | None = None
    tax: Decimal | None = None
    tax_inclusion: TaxInclusion = TaxInclusion.UNKNOWN
    total_price: Decimal
    currency: str
    source_platform: str = "official"
    source_method: str = "public_booking_page"
    source_property_id: str | None = None
    source_url: str
    status: ScrapeStatus
    fx_rate_to_twd: Decimal | None = None
    cpi_index: Decimal | None = None
    cpi_base_index: Decimal | None = None

    @model_validator(mode="after")
    def synchronize_stay_length(self):
        actual_nights = (self.check_out - self.check_in).days
        if actual_nights < 1:
            raise ValueError("check_out must be after check_in")
        self.nights = actual_nights
        return self

    @computed_field
    @property
    def nightly_adr_twd(self) -> Decimal | None:
        return self.total_twd / self.nights if self.total_twd and self.nights else None

    @computed_field
    @property
    def price_per_sqm(self) -> Decimal | None:
        return self.nightly_adr_twd / self.room_size_sqm if self.room_size_sqm and self.nightly_adr_twd else None

    @computed_field
    @property
    def total_twd(self) -> Decimal | None:
        if self.currency == "TWD":
            return self.total_price
        return self.total_price * self.fx_rate_to_twd if self.fx_rate_to_twd else None

    @computed_field
    @property
    def cpi_adjusted_twd(self) -> Decimal | None:
        if not self.nightly_adr_twd or not self.cpi_index or not self.cpi_base_index:
            return None
        return self.nightly_adr_twd * self.cpi_base_index / self.cpi_index

    @computed_field
    @property
    def size_band(self) -> str:
        if self.room_size_sqm is None:
            return "unknown"
        size = float(self.room_size_sqm)
        if size < 45:
            return "<45㎡"
        if size < 60:
            return "45–59㎡"
        if size < 80:
            return "60–79㎡"
        return "80㎡+"


class JobResult(BaseModel):
    started_at: datetime
    finished_at: datetime
    observations: int
    failures: list[dict[str, str]] = Field(default_factory=list)
    priority_live_rows: dict[str, int] = Field(default_factory=dict)
    core_missing_dates: dict[str, list[date]] = Field(default_factory=dict)
    priority_already_covered: list[str] = Field(default_factory=list)
    storage_backend: str
