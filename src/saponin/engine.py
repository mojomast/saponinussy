"""Deterministic surfactant-chemistry triage rules for Saponin."""
from __future__ import annotations

from .models import (
    Additive,
    AgitationTool,
    AttemptContext,
    DoseRank,
    Hardness,
    ItemContext,
    Material,
    MechanismReport,
    RinseAccess,
    SampleCase,
    ScoreCard,
    SoilClass,
    SoilContext,
    TriageRequest,
    WaterContext,
    WaterTemp,
)


def _clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, int(value)))


def chemical_warnings(additives: list[Additive]) -> list[str]:
    used = set(additives)
    warnings: list[str] = []
    acid = Additive.vinegar_acid in used
    bleach = Additive.bleach in used
    ammonia = Additive.ammonia in used
    unknown = Additive.unknown_product in used
    if bleach and acid:
        warnings.append("STOP: never mix bleach with vinegar/acids; chlorine gas can form. Rinse away residues and ventilate.")
    if bleach and ammonia:
        warnings.append("STOP: never mix bleach with ammonia; toxic chloramine vapors can form. Leave the area if fumes occur.")
    if unknown and (bleach or acid or ammonia or Additive.degreaser in used):
        warnings.append("STOP: do not combine unknown cleaners with other products. Follow labels and use water/mechanical cleaning instead.")
    if Additive.degreaser in used and bleach:
        warnings.append("Do not pair degreasers with bleach unless the product label explicitly says it is safe.")
    return warnings


def material_warnings(item: ItemContext, soil: SoilContext, attempt: AttemptContext, water: WaterContext) -> list[str]:
    warnings: list[str] = []
    additives = set(attempt.additives_used)
    if item.material == Material.nonstick:
        if attempt.agitation_tool == AgitationTool.abrasive_pad:
            warnings.append("Nonstick coating: avoid abrasive pads and metal scraping; coating damage can worsen sticking and food-contact safety.")
        if water.temperature_available == WaterTemp.hot or attempt.water_temp_used == WaterTemp.hot:
            warnings.append("Nonstick coating: use warm rather than extreme heat; do not thermal-shock or overheat empty pans.")
    if item.material == Material.cast_iron:
        if Additive.vinegar_acid in additives or soil.soil_class in {SoilClass.hard_water_spots, SoilClass.soap_scum}:
            warnings.append("Cast iron: acids and long soaks can strip seasoning or promote rust; dry promptly and re-oil if needed.")
        if attempt.dwell_minutes > 30:
            warnings.append("Cast iron: avoid long water soaks; use short warm dwell, scraper/brush, dry heat, and re-oil.")
    if item.material == Material.aluminum:
        if Additive.vinegar_acid in additives or Additive.baking_soda_alkaline in additives or Additive.degreaser in additives:
            warnings.append("Aluminum: strong acid/alkaline cleaners can darken or pit it; prefer mild detergent and soft tools.")
    if item.material == Material.stone:
        if Additive.vinegar_acid in additives:
            warnings.append("Stone: acids can etch calcium-based stone; avoid vinegar/citric acid on stone sinks or counters.")
    if item.material == Material.wood:
        if attempt.dwell_minutes > 10 or water.temperature_available == WaterTemp.hot:
            warnings.append("Wood: avoid soaking and high heat; clean briefly, rinse, and dry upright to prevent swelling/cracks.")
    if item.material in {Material.plastic, Material.silicone_rubber}:
        if water.temperature_available == WaterTemp.hot and item.heat_tolerance == "low":
            warnings.append("Plastic/rubber: avoid high heat if heat tolerance is low; warping can trap soils and pigments.")
        if item.scratched and item.food_contact:
            warnings.append("Scratched food-contact plastic can retain pigment/grease; retire if odors, staining, or rough grooves persist.")
    if item.material == Material.unknown:
        warnings.append("Unknown material: start with mild detergent, warm water, short dwell, and non-abrasive tools before chemical escalation.")
    return warnings


def score_request(req: TriageRequest) -> ScoreCard:
    item, soil, water, attempt = req.item, req.soil, req.water, req.attempt
    dose = attempt.detergent_dose
    additives = set(attempt.additives_used)

    wetting = 10
    if soil.water_beads:
        wetting += 35
    if item.material in {Material.plastic, Material.silicone_rubber}:
        wetting += 12
    if item.scratched:
        wetting += 10
    if attempt.dwell_minutes < 2:
        wetting += 18
    if dose in {DoseRank.none, DoseRank.low}:
        wetting += 15
    if soil.oil_level >= 3:
        wetting += 8

    emulsification = soil.oil_level * 12
    if soil.soil_class in {SoilClass.fresh_oil, SoilClass.cooled_fat, SoilClass.tomato_oil_pigment, SoilClass.spice_paste, SoilClass.mixed}:
        emulsification += 18
    if dose in {DoseRank.none, DoseRank.low}:
        emulsification += 25
    if attempt.water_temp_used == WaterTemp.cold:
        emulsification += 12
    if not attempt.pre_scraped and soil.oil_level >= 3:
        emulsification += 15
    if attempt.greasy_sponge_reused:
        emulsification += 15

    viscosity = 5
    if soil.soil_class == SoilClass.cooled_fat:
        viscosity += 38
    if attempt.water_temp_used == WaterTemp.cold and soil.oil_level >= 2:
        viscosity += 25
    if water.temperature_available == WaterTemp.cold:
        viscosity += 10
    if soil.age_hours > 12:
        viscosity += 8

    mineral = soil.mineral_rank * 15
    if water.hardness == Hardness.hard:
        mineral += 25
    if water.spotting_history or soil.cloudy_or_white_film:
        mineral += 20
    if soil.soil_class in {SoilClass.soap_scum, SoilClass.hard_water_spots}:
        mineral += 30
    if dose in {DoseRank.high, DoseRank.excessive} and water.hardness in {Hardness.hard, Hardness.unknown}:
        mineral += 8

    detergent_residue = 5
    if dose == DoseRank.high:
        detergent_residue += 25
    if dose == DoseRank.excessive:
        detergent_residue += 40
    if attempt.rinse_quality == "weak" or water.rinse_access in {RinseAccess.weak, RinseAccess.basin}:
        detergent_residue += 25
    if soil.slippery_after_rinse:
        detergent_residue += 25
    if water.hardness == Hardness.hard and Additive.soap in additives:
        detergent_residue += 15

    redeposition = 8
    if attempt.greasy_sponge_reused:
        redeposition += 30
    if water.rinse_access == RinseAccess.basin:
        redeposition += 20
    if not attempt.pre_scraped and soil.oil_level >= 3:
        redeposition += 18
    if attempt.rinse_quality == "weak":
        redeposition += 15

    polymerized = soil.baked_on_rank * 15
    if soil.soil_class in {SoilClass.polymerized_oil, SoilClass.burnt_carbon}:
        polymerized += 35
    if soil.prior_heat:
        polymerized += 18
    if soil.age_hours > 48:
        polymerized += 10

    material_risk = len(material_warnings(item, soil, attempt, water)) * 18
    if item.material in {Material.nonstick, Material.cast_iron, Material.aluminum, Material.stone, Material.wood}:
        material_risk += 10
    chemical_risk = len(chemical_warnings(attempt.additives_used)) * 35
    if req.skin_sensitive and (Additive.degreaser in additives or Additive.bleach in additives or Additive.ammonia in additives):
        chemical_risk += 15
    if req.child_pet_exposure and any(a in additives for a in [Additive.bleach, Additive.ammonia, Additive.degreaser, Additive.unknown_product]):
        chemical_risk += 15

    return ScoreCard(
        wetting=_clamp(wetting),
        emulsification=_clamp(emulsification),
        viscosity=_clamp(viscosity),
        mineral=_clamp(mineral),
        redeposition=_clamp(redeposition),
        detergent_residue=_clamp(detergent_residue),
        polymerized_film=_clamp(polymerized),
        material_risk=_clamp(material_risk),
        chemical_risk=_clamp(chemical_risk),
    )


def diagnose(req: TriageRequest) -> MechanismReport:
    scores = score_request(req)
    safety = chemical_warnings(req.attempt.additives_used)
    mat_warnings = material_warnings(req.item, req.soil, req.attempt, req.water)
    all_scores = {
        "wetting failure": scores.wetting,
        "emulsification deficit": scores.emulsification,
        "fat viscosity/softening limit": scores.viscosity,
        "mineral or soap-scum film": scores.mineral,
        "soil redeposition": scores.redeposition,
        "over-detergent residue": scores.detergent_residue,
        "polymerized/baked-on film": scores.polymerized_film,
        "material safety limit": scores.material_risk,
        "chemical mixing risk": scores.chemical_risk,
    }
    primary = max(all_scores, key=all_scores.get)
    missing = [name for name, score in all_scores.items() if score >= 45]
    if not missing:
        missing = [primary]

    if safety:
        safe_next = "Stop chemical escalation. Ventilate if there are fumes, rinse with plenty of water only when safe to do so, and follow product-label/poison-control guidance."
        why = "The attempted route creates a chemical incompatibility risk, so cleaning efficiency is secondary to exposure control."
        trial = "One-variable trial: after residues are fully rinsed and the item is safe, restart with plain warm water, mild dish detergent, and a clean tool—no mixed additives."
    elif primary == "over-detergent residue":
        safe_next = "Use less detergent, wash with clean warm water, then perform a thorough running-water rinse until slipperiness and foam collapse."
        why = "Extra surfactant can remain above the rinse threshold, especially with weak rinsing or hard water, making clean items feel slick."
        trial = "One-variable trial: keep the same tool and temperature, but cut detergent dose to normal/low and double the rinse time."
    elif primary == "mineral or soap-scum film":
        safe_next = "Treat this as mineral film: first rewash with detergent and a thorough rinse; use a mild acid only if the material tolerates acid, then rinse well."
        why = "Calcium/magnesium can form cloudy deposits or soap scum; adding more detergent often increases residue instead of dissolving minerals."
        trial = "One-variable trial: switch from basin rinse to running-water rinse, or test a small acid-safe spot on glass/stainless only."
    elif primary == "polymerized/baked-on film":
        safe_next = "Pre-scrape loose soil, apply warm detergent dwell, then use material-safe shear; repeat gently rather than jumping to harsh chemicals."
        why = "High heat can polymerize oils into a crosslinked sticky film that ordinary short washing will not emulsify quickly."
        trial = "One-variable trial: increase dwell to 15 minutes with warm detergent before scrubbing; do not change chemicals at the same time."
    elif primary == "fat viscosity/softening limit":
        safe_next = "Scrape bulk fat into trash, warm the surface within material limits, add normal detergent, allow 5–10 minutes dwell, then brush/sponge and rinse."
        why = "Cold or cooled fats are viscous/solid; surfactants need softening plus shear to break them into micelle-carried droplets."
        trial = "One-variable trial: change only temperature from cold to warm and compare how easily the fat detaches."
    elif primary == "emulsification deficit":
        safe_next = "Pre-scrape heavy oil, use a normal dose of dish detergent in warm water, agitate with a clean brush/sponge, and refresh dirty wash water."
        why = "There is more oil than the current surfactant/shear system can disperse, so grease smears or redeposits."
        trial = "One-variable trial: keep dose normal but add pre-scraping before washing to lower the oil load."
    elif primary == "wetting failure":
        safe_next = "Use warm water plus detergent dwell so the cleaner can spread under the hydrophobic film before scrubbing."
        why = "Plain water beads on grease or scratched hydrophobic surfaces; insufficient contact time prevents surfactant penetration."
        trial = "One-variable trial: increase dwell from near-zero to 5 minutes before using the same tool."
    elif primary == "soil redeposition":
        safe_next = "Switch to a clean sponge/brush, dump greasy basin water, pre-scrape, and rinse under running water."
        why = "Detached oil is returning from the sponge or wash water instead of leaving the item."
        trial = "One-variable trial: use a clean tool while holding detergent, dwell, and temperature constant."
    else:
        safe_next = "Choose the mildest material-safe path: warm detergent, short dwell, soft tool, and thorough rinse."
        why = "The limiting factor is protecting the surface while making small controlled changes."
        trial = "One-variable trial: improve mechanical shear with a safer tool rather than stronger chemistry."

    detergent_guidance = "Aim for enough detergent to keep oil dispersed, not maximum foam. Low/no dose can miss the micelle zone; high/excessive dose with weak rinse can leave slippery residue."
    rinse_guidance = "Rinse is a separate cleaning step: remove loosened soil and surplus surfactant with running water when possible; basin rinses redeposit grease more easily."
    avoid = [
        "Do not mix bleach with vinegar/acids, ammonia, degreasers, or unknown cleaners.",
        "Do not use abrasives on nonstick coatings or scratched food-contact plastics.",
        "Do not soak cast iron or wood for long periods.",
        "Do not infer sanitation/disinfection from grease removal; follow authoritative guidance for baby/medical sanitation.",
    ]
    if req.skin_sensitive:
        safety.append("Skin sensitivity: wear gloves, avoid aerosols/fumes, and prefer mild detergent plus mechanical action.")
    if req.child_pet_exposure:
        safety.append("Child/pet exposure: keep cleaners and soaking items inaccessible; rinse food-contact surfaces thoroughly.")

    escalation = None
    if scores.chemical_risk >= 35:
        escalation = "Escalate to product-label instructions, poison control, or local emergency guidance if fumes, burns, or respiratory irritation occur."
    elif req.item.food_contact and req.item.material == Material.plastic and req.item.scratched and req.soil.pigment_rank >= 3:
        escalation = "Consider retiring deeply scratched/stained food-contact plastic if odor, roughness, or orange oil staining persists."
    elif scores.material_risk >= 45:
        escalation = "If the item is valuable, coated, antique, or uncertain, consult manufacturer guidance or a professional before stronger chemicals/abrasives."

    chemistry_note = (
        "Saponin maps the problem to surfactant mechanisms: wetting lowers interfacial tension, micelles carry oils away, "
        "alkalinity and builders can help selected soils, heat lowers fat viscosity, and rinse removes dispersed soil plus surplus surfactant."
    )
    return MechanismReport(
        primary_diagnosis=primary,
        missing_mechanisms=missing,
        scores=scores,
        safe_next_step=safe_next,
        why_previous_failed=why,
        one_variable_trial=trial,
        detergent_guidance=detergent_guidance,
        rinse_guidance=rinse_guidance,
        safety_warnings=safety,
        material_warnings=mat_warnings,
        avoid=avoid,
        chemistry_note=chemistry_note,
        escalation=escalation,
        protocol_slug=suggest_protocol(req),
    )


def suggest_protocol(req: TriageRequest) -> str | None:
    if req.item.material == Material.plastic and req.soil.soil_class == SoilClass.tomato_oil_pigment:
        return "tomato-container"
    if req.item.material in {Material.stainless_steel, Material.cast_iron, Material.nonstick} and req.soil.soil_class in {SoilClass.fresh_oil, SoilClass.cooled_fat}:
        return "greasy-pan"
    if req.item.material == Material.glass and (req.soil.cloudy_or_white_film or req.soil.soil_class == SoilClass.hard_water_spots):
        return "cloudy-glass"
    if req.item.material == Material.silicone_rubber:
        return "blender-gasket"
    if "filter" in req.item.label.lower() or req.soil.soil_class == SoilClass.polymerized_oil:
        return "range-filter"
    return None


PROTOCOLS = {
    "tomato-container": {
        "title": "Tomato-oil plastic container protocol",
        "steps": ["Prewipe orange oil", "Warm detergent soak 10–15 minutes", "Shake with warm soapy water", "Rinse thoroughly", "Use sunlight/oxygen-safe deodorizing only if material allows", "Retire deeply scratched food-contact plastic"],
    },
    "greasy-pan": {
        "title": "Greasy pan protocol",
        "steps": ["Scrape bulk grease to trash", "Warm detergent dwell", "Brush/sponge shear", "Refresh wash water if slick", "Rinse until no slippery film remains"],
    },
    "cloudy-glass": {
        "title": "Cloudy glass hard-water protocol",
        "steps": ["Differentiate mineral haze from grease", "Wash and rinse thoroughly", "If glass only, spot-test mild acid", "Rinse and dry", "Reduce detergent dose in hard water if residue recurs"],
    },
    "blender-gasket": {
        "title": "Blender gasket protocol",
        "steps": ["Disassemble if manufacturer allows", "Warm detergent dwell", "Use small brush for crevices", "Avoid bleach/ammonia mixing", "Dry fully before reassembly"],
    },
    "range-filter": {
        "title": "Range-filter polymerized grease protocol",
        "steps": ["Ventilate and wear gloves", "Prewipe loose oil", "Warm detergent/degreasing soak only if label/material safe", "Brush gently", "Rinse and repeat rather than mixing chemicals"],
    },
}


def sample_cases() -> list[SampleCase]:
    return [
        SampleCase(
            slug="greasy-pan-cold-water",
            title="Greasy pan washed cold",
            description="Cooled fat, no pre-scrape, cold water, greasy sponge reuse.",
            request=TriageRequest(
                item=ItemContext(label="stainless skillet", material=Material.stainless_steel),
                soil=SoilContext(soil_class=SoilClass.cooled_fat, oil_level=5, age_hours=2),
                water=WaterContext(hardness=Hardness.moderate, temperature_available=WaterTemp.warm),
                attempt=AttemptContext(detergent_dose=DoseRank.normal, water_temp_used=WaterTemp.cold, pre_scraped=False, greasy_sponge_reused=True),
            ),
        ),
        SampleCase(
            slug="tomato-plastic",
            title="Orange tomato-oil plastic container",
            description="Pigmented oil absorbed by scratched plastic.",
            request=TriageRequest(
                item=ItemContext(label="meal-prep container", material=Material.plastic, scratched=True, heat_tolerance="low"),
                soil=SoilContext(soil_class=SoilClass.tomato_oil_pigment, oil_level=3, pigment_rank=5, water_beads=True),
                water=WaterContext(hardness=Hardness.unknown, temperature_available=WaterTemp.warm),
                attempt=AttemptContext(detergent_dose=DoseRank.high, rinse_quality="normal"),
            ),
        ),
        SampleCase(
            slug="cloudy-glass-hard-water",
            title="Cloudy glass after repeated washing",
            description="Hard-water spotting and excess detergent residue.",
            request=TriageRequest(
                item=ItemContext(label="drinking glass", material=Material.glass),
                soil=SoilContext(soil_class=SoilClass.hard_water_spots, mineral_rank=4, cloudy_or_white_film=True, slippery_after_rinse=True),
                water=WaterContext(hardness=Hardness.hard, rinse_access=RinseAccess.basin, spotting_history=True),
                attempt=AttemptContext(detergent_dose=DoseRank.excessive, rinse_quality="weak"),
            ),
        ),
        SampleCase(
            slug="blender-gasket-smoothie",
            title="Blender gasket with smoothie residue",
            description="Rubber crevice needs wetting, dwell, and brush rather than harsh mixing.",
            request=TriageRequest(
                item=ItemContext(label="blender gasket", material=Material.silicone_rubber),
                soil=SoilContext(soil_class=SoilClass.protein, oil_level=1, age_hours=8),
                water=WaterContext(temperature_available=WaterTemp.warm),
                attempt=AttemptContext(detergent_dose=DoseRank.low, dwell_minutes=0, agitation_tool=AgitationTool.none),
            ),
        ),
        SampleCase(
            slug="range-filter-baked-grease",
            title="Range filter with baked-on grease",
            description="Old heated oil film where polymerization dominates.",
            request=TriageRequest(
                item=ItemContext(label="range hood filter", material=Material.aluminum, food_contact=False),
                soil=SoilContext(soil_class=SoilClass.polymerized_oil, oil_level=5, baked_on_rank=5, prior_heat=True, age_hours=200),
                water=WaterContext(temperature_available=WaterTemp.hot),
                attempt=AttemptContext(additives_used=[Additive.degreaser], detergent_dose=DoseRank.normal, dwell_minutes=5),
            ),
        ),
    ]
