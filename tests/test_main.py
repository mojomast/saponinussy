from fastapi.testclient import TestClient

from saponin.engine import PROTOCOLS, chemical_warnings, diagnose, sample_cases, score_request
from saponin.main import app
from saponin.models import (
    Additive,
    AgitationTool,
    AttemptContext,
    DoseRank,
    Hardness,
    ItemContext,
    Material,
    RinseAccess,
    SoilClass,
    SoilContext,
    TriageRequest,
    WaterContext,
    WaterTemp,
)

client = TestClient(app)


def make_req(**overrides):
    data = {
        "item": ItemContext(label="test pan", material=Material.stainless_steel),
        "soil": SoilContext(soil_class=SoilClass.fresh_oil, oil_level=3),
        "water": WaterContext(hardness=Hardness.moderate, temperature_available=WaterTemp.warm),
        "attempt": AttemptContext(detergent_dose=DoseRank.normal),
    }
    data.update(overrides)
    return TriageRequest(**data)


# Route tests

def test_home_page_loads_and_names_app():
    response = client.get("/")
    assert response.status_code == 200
    assert "Saponin" in response.text
    assert "Why is this still dirty" in response.text


def test_health_route():
    assert client.get("/health").json() == {"status": "ok", "app": "saponin"}


def test_protocols_page_lists_cards():
    response = client.get("/protocols")
    assert response.status_code == 200
    assert "Tomato-oil plastic container protocol" in response.text
    assert "Range-filter polymerized grease protocol" in response.text


def test_samples_api_returns_five_cases():
    response = client.get("/api/samples")
    assert response.status_code == 200
    slugs = {case["slug"] for case in response.json()}
    assert {"greasy-pan-cold-water", "tomato-plastic", "cloudy-glass-hard-water", "blender-gasket-smoothie", "range-filter-baked-grease"} <= slugs


def test_sample_detail_returns_report():
    response = client.get("/api/samples/cloudy-glass-hard-water")
    assert response.status_code == 200
    body = response.json()
    assert body["case"]["slug"] == "cloudy-glass-hard-water"
    assert "report" in body
    assert body["report"]["primary_diagnosis"] in {"mineral or soap-scum film", "over-detergent residue"}


def test_unknown_sample_lists_available():
    body = client.get("/api/samples/nope").json()
    assert body["error"] == "sample not found"
    assert "greasy-pan-cold-water" in body["available"]


def test_analyze_api_greasy_pan_json():
    req = make_req(
        soil=SoilContext(soil_class=SoilClass.cooled_fat, oil_level=5),
        attempt=AttemptContext(water_temp_used=WaterTemp.cold, pre_scraped=False, greasy_sponge_reused=True),
    )
    response = client.post("/api/analyze", json=req.model_dump(mode="json"))
    assert response.status_code == 200
    body = response.json()
    assert body["scores"]["emulsification"] >= 45
    assert "warm" in body["safe_next_step"].lower() or "scrape" in body["safe_next_step"].lower()


def test_analyze_form_returns_report_html():
    response = client.post(
        "/analyze",
        data={
            "label": "cloudy glass",
            "material": "glass",
            "soil_class": "hard_water_spots",
            "mineral_rank": "5",
            "hardness": "hard",
            "rinse_access": "basin",
            "detergent_dose": "excessive",
            "slippery_after_rinse": "true",
            "cloudy_or_white_film": "true",
            "additives_used": "dish_detergent",
        },
    )
    assert response.status_code == 200
    assert "Mechanism card for cloudy glass" in response.text
    assert "mineral" in response.text.lower() or "detergent residue" in response.text.lower()


# Domain scoring and diagnosis tests

def test_cold_high_fat_raises_emulsification_and_viscosity():
    scores = score_request(make_req(soil=SoilContext(soil_class=SoilClass.cooled_fat, oil_level=5), attempt=AttemptContext(water_temp_used=WaterTemp.cold, detergent_dose=DoseRank.low)))
    assert scores.emulsification >= 80
    assert scores.viscosity >= 60


def test_warm_dwell_prescrape_improves_greasy_pan_scores():
    bad = score_request(make_req(soil=SoilContext(soil_class=SoilClass.cooled_fat, oil_level=5), attempt=AttemptContext(water_temp_used=WaterTemp.cold, pre_scraped=False, greasy_sponge_reused=True, dwell_minutes=0)))
    improved = score_request(make_req(soil=SoilContext(soil_class=SoilClass.cooled_fat, oil_level=5), attempt=AttemptContext(water_temp_used=WaterTemp.warm, pre_scraped=True, greasy_sponge_reused=False, dwell_minutes=10, agitation_tool=AgitationTool.brush)))
    assert improved.emulsification < bad.emulsification
    assert improved.redeposition < bad.redeposition
    assert improved.wetting < bad.wetting


def test_excessive_detergent_weak_rinse_triggers_residue():
    report = diagnose(make_req(soil=SoilContext(slippery_after_rinse=True), water=WaterContext(rinse_access=RinseAccess.weak), attempt=AttemptContext(detergent_dose=DoseRank.excessive, rinse_quality="weak")))
    assert report.scores.detergent_residue >= 90
    assert report.primary_diagnosis == "over-detergent residue"
    assert "less detergent" in report.safe_next_step


def test_low_detergent_high_oil_triggers_emulsification_deficit():
    report = diagnose(make_req(soil=SoilContext(soil_class=SoilClass.fresh_oil, oil_level=5), attempt=AttemptContext(detergent_dose=DoseRank.low, pre_scraped=False)))
    assert report.scores.emulsification >= 80
    assert any("emulsification" in m for m in report.missing_mechanisms)


def test_hard_water_cloudy_glass_triggers_mineral_card():
    report = diagnose(make_req(item=ItemContext(label="glass", material=Material.glass), soil=SoilContext(soil_class=SoilClass.hard_water_spots, mineral_rank=5, cloudy_or_white_film=True), water=WaterContext(hardness=Hardness.hard, spotting_history=True)))
    assert report.scores.mineral >= 90
    assert report.primary_diagnosis == "mineral or soap-scum film"
    assert "mineral" in report.safe_next_step


def test_polymerized_oil_diagnosis_for_range_filter():
    report = diagnose(make_req(item=ItemContext(label="range filter", material=Material.aluminum, food_contact=False), soil=SoilContext(soil_class=SoilClass.polymerized_oil, baked_on_rank=5, prior_heat=True, age_hours=100)))
    assert report.scores.polymerized_film >= 90
    assert report.primary_diagnosis == "polymerized/baked-on film"
    assert report.protocol_slug == "range-filter"


def test_wetting_failure_from_beading_zero_dwell_plastic():
    report = diagnose(make_req(item=ItemContext(label="container", material=Material.plastic, scratched=True), soil=SoilContext(soil_class=SoilClass.tomato_oil_pigment, oil_level=2, water_beads=True), attempt=AttemptContext(dwell_minutes=0, detergent_dose=DoseRank.low)))
    assert report.scores.wetting >= 80
    assert "wetting failure" in report.missing_mechanisms
    assert report.protocol_slug == "tomato-container"


def test_redeposition_from_greasy_sponge_and_basin():
    report = diagnose(make_req(water=WaterContext(rinse_access=RinseAccess.basin), attempt=AttemptContext(greasy_sponge_reused=True, pre_scraped=False, rinse_quality="weak"), soil=SoilContext(oil_level=5)))
    assert report.scores.redeposition >= 80
    assert any("redeposition" in m for m in report.missing_mechanisms)


# Safety guardrails

def test_bleach_acid_warning_blocks_mixing():
    warnings = chemical_warnings([Additive.bleach, Additive.vinegar_acid])
    assert any("never mix bleach with vinegar" in w for w in warnings)


def test_bleach_ammonia_warning_blocks_mixing():
    report = diagnose(make_req(attempt=AttemptContext(additives_used=[Additive.bleach, Additive.ammonia])))
    assert report.scores.chemical_risk >= 35
    assert any("ammonia" in w for w in report.safety_warnings)
    assert "Stop chemical escalation" in report.safe_next_step


def test_unknown_product_mixing_warning():
    report = diagnose(make_req(attempt=AttemptContext(additives_used=[Additive.unknown_product, Additive.degreaser])))
    assert any("unknown cleaners" in w for w in report.safety_warnings)


def test_nonstick_abrasive_material_warning():
    report = diagnose(make_req(item=ItemContext(label="nonstick pan", material=Material.nonstick), attempt=AttemptContext(agitation_tool=AgitationTool.abrasive_pad)))
    assert any("Nonstick" in w and "abrasive" in w for w in report.material_warnings)


def test_cast_iron_long_soak_warning():
    report = diagnose(make_req(item=ItemContext(label="cast iron", material=Material.cast_iron), attempt=AttemptContext(dwell_minutes=60, additives_used=[Additive.vinegar_acid])))
    assert any("Cast iron" in w for w in report.material_warnings)


def test_aluminum_acid_or_alkaline_warning():
    report = diagnose(make_req(item=ItemContext(label="aluminum pot", material=Material.aluminum), attempt=AttemptContext(additives_used=[Additive.baking_soda_alkaline])))
    assert any("Aluminum" in w for w in report.material_warnings)


def test_stone_acid_warning():
    report = diagnose(make_req(item=ItemContext(label="stone sink", material=Material.stone), attempt=AttemptContext(additives_used=[Additive.vinegar_acid])))
    assert any("Stone" in w for w in report.material_warnings)


def test_wood_high_heat_or_soak_warning():
    report = diagnose(make_req(item=ItemContext(label="wood spoon", material=Material.wood), water=WaterContext(temperature_available=WaterTemp.hot), attempt=AttemptContext(dwell_minutes=20)))
    assert any("Wood" in w for w in report.material_warnings)


def test_skin_and_child_pet_warnings_are_added():
    report = diagnose(make_req(attempt=AttemptContext(additives_used=[Additive.degreaser]), skin_sensitive=True, child_pet_exposure=True))
    joined = " ".join(report.safety_warnings)
    assert "Skin sensitivity" in joined
    assert "Child/pet exposure" in joined


def test_scratched_food_plastic_escalation():
    report = diagnose(make_req(item=ItemContext(label="plastic box", material=Material.plastic, scratched=True), soil=SoilContext(soil_class=SoilClass.tomato_oil_pigment, pigment_rank=5)))
    assert report.escalation is not None
    assert "retiring" in report.escalation


def test_all_protocol_slugs_exist():
    assert {"tomato-container", "greasy-pan", "cloudy-glass", "blender-gasket", "range-filter"} <= set(PROTOCOLS)


def test_sample_cases_generate_distinct_primary_diagnoses():
    diagnoses = {case.slug: diagnose(case.request).primary_diagnosis for case in sample_cases()}
    assert diagnoses["greasy-pan-cold-water"] in {"emulsification deficit", "fat viscosity/softening limit", "soil redeposition"}
    assert diagnoses["range-filter-baked-grease"] == "polymerized/baked-on film"
    assert diagnoses["cloudy-glass-hard-water"] in {"mineral or soap-scum film", "over-detergent residue"}
