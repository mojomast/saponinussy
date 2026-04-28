"""Domain models for Saponin's deterministic dishwashing triage engine."""
from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator


class Material(str, Enum):
    stainless_steel = "stainless_steel"
    nonstick = "nonstick"
    cast_iron = "cast_iron"
    aluminum = "aluminum"
    glass = "glass"
    plastic = "plastic"
    silicone_rubber = "silicone_rubber"
    wood = "wood"
    stone = "stone"
    ceramic = "ceramic"
    unknown = "unknown"


class SoilClass(str, Enum):
    fresh_oil = "fresh_oil"
    cooled_fat = "cooled_fat"
    polymerized_oil = "polymerized_oil"
    starch_film = "starch_film"
    protein = "protein"
    tomato_oil_pigment = "tomato_oil_pigment"
    tannin = "tannin"
    dairy = "dairy"
    soap_scum = "soap_scum"
    hard_water_spots = "hard_water_spots"
    sticky_sugar = "sticky_sugar"
    spice_paste = "spice_paste"
    burnt_carbon = "burnt_carbon"
    mixed = "mixed"


class WaterTemp(str, Enum):
    cold = "cold"
    warm = "warm"
    hot = "hot"


class Hardness(str, Enum):
    soft = "soft"
    moderate = "moderate"
    hard = "hard"
    unknown = "unknown"


class RinseAccess(str, Enum):
    weak = "weak"
    basin = "basin"
    running = "running"


class AgitationTool(str, Enum):
    none = "none"
    soft_sponge = "soft_sponge"
    brush = "brush"
    scraper = "scraper"
    abrasive_pad = "abrasive_pad"
    dishwasher = "dishwasher"
    shake = "shake"


class Additive(str, Enum):
    none = "none"
    dish_detergent = "dish_detergent"
    soap = "soap"
    vinegar_acid = "vinegar_acid"
    baking_soda_alkaline = "baking_soda_alkaline"
    bleach = "bleach"
    ammonia = "ammonia"
    enzyme_cleaner = "enzyme_cleaner"
    degreaser = "degreaser"
    unknown_product = "unknown_product"


class DoseRank(str, Enum):
    none = "none"
    low = "low"
    normal = "normal"
    high = "high"
    excessive = "excessive"


class ItemContext(BaseModel):
    label: str = Field(default="dish item", min_length=1, max_length=80)
    material: Material = Material.unknown
    food_contact: bool = True
    coating: str = "none"
    scratched: bool = False
    dishwasher_safe: bool | None = None
    heat_tolerance: str = "normal"  # low, normal, high
    abrasive_tolerance: str = "normal"  # low, normal, high
    notes: str = ""


class SoilContext(BaseModel):
    soil_class: SoilClass = SoilClass.mixed
    oil_level: int = Field(default=2, ge=0, le=5)
    baked_on_rank: int = Field(default=0, ge=0, le=5)
    mineral_rank: int = Field(default=0, ge=0, le=5)
    pigment_rank: int = Field(default=0, ge=0, le=5)
    age_hours: float = Field(default=1, ge=0, le=10000)
    prior_heat: bool = False
    water_beads: bool = False
    slippery_after_rinse: bool = False
    cloudy_or_white_film: bool = False


class WaterContext(BaseModel):
    hardness: Hardness = Hardness.unknown
    temperature_available: WaterTemp = WaterTemp.warm
    rinse_access: RinseAccess = RinseAccess.running
    spotting_history: bool = False
    basin_or_running: str = "running"


class AttemptContext(BaseModel):
    detergent_dose: DoseRank = DoseRank.normal
    dwell_minutes: int = Field(default=2, ge=0, le=1440)
    agitation_tool: AgitationTool = AgitationTool.soft_sponge
    water_temp_used: WaterTemp = WaterTemp.warm
    additives_used: list[Additive] = Field(default_factory=lambda: [Additive.dish_detergent])
    rinse_quality: str = "normal"  # weak, normal, thorough
    pre_scraped: bool = False
    greasy_sponge_reused: bool = False
    result_notes: str = ""

    @field_validator("additives_used", mode="before")
    @classmethod
    def normalize_additives(cls, value: Any) -> Any:
        if value is None or value == "":
            return [Additive.none]
        if isinstance(value, str):
            return [v for v in value.split(",") if v]
        return value


class TriageRequest(BaseModel):
    item: ItemContext = Field(default_factory=ItemContext)
    soil: SoilContext = Field(default_factory=SoilContext)
    water: WaterContext = Field(default_factory=WaterContext)
    attempt: AttemptContext = Field(default_factory=AttemptContext)
    skin_sensitive: bool = False
    child_pet_exposure: bool = False


class ScoreCard(BaseModel):
    wetting: int
    emulsification: int
    viscosity: int
    mineral: int
    redeposition: int
    detergent_residue: int
    polymerized_film: int
    material_risk: int
    chemical_risk: int


class MechanismReport(BaseModel):
    primary_diagnosis: str
    missing_mechanisms: list[str]
    scores: ScoreCard
    safe_next_step: str
    why_previous_failed: str
    one_variable_trial: str
    detergent_guidance: str
    rinse_guidance: str
    safety_warnings: list[str]
    material_warnings: list[str]
    avoid: list[str]
    chemistry_note: str
    escalation: str | None = None
    protocol_slug: str | None = None


class SampleCase(BaseModel):
    slug: str
    title: str
    description: str
    request: TriageRequest
