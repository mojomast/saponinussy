from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

from .engine import PROTOCOLS, diagnose, sample_cases
from .models import (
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

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def create_app() -> FastAPI:
    app = FastAPI(
        title="Saponin",
        description="Local-first surfactant chemistry triage for dishwashing grease, films, and material-safe cleaning.",
        version="0.1.0",
    )
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "materials": list(Material),
                "soils": list(SoilClass),
                "temps": list(WaterTemp),
                "hardnesses": list(Hardness),
                "rinses": list(RinseAccess),
                "doses": list(DoseRank),
                "tools": list(AgitationTool),
                "additives": list(Additive),
                "samples": sample_cases(),
            },
        )

    @app.post("/analyze", response_class=HTMLResponse)
    def analyze_form(
        request: Request,
        label: Annotated[str, Form()] = "dish item",
        material: Annotated[Material, Form()] = Material.unknown,
        food_contact: Annotated[bool, Form()] = True,
        scratched: Annotated[bool, Form()] = False,
        heat_tolerance: Annotated[str, Form()] = "normal",
        abrasive_tolerance: Annotated[str, Form()] = "normal",
        soil_class: Annotated[SoilClass, Form()] = SoilClass.mixed,
        oil_level: Annotated[int, Form()] = 2,
        baked_on_rank: Annotated[int, Form()] = 0,
        mineral_rank: Annotated[int, Form()] = 0,
        pigment_rank: Annotated[int, Form()] = 0,
        age_hours: Annotated[float, Form()] = 1,
        prior_heat: Annotated[bool, Form()] = False,
        water_beads: Annotated[bool, Form()] = False,
        slippery_after_rinse: Annotated[bool, Form()] = False,
        cloudy_or_white_film: Annotated[bool, Form()] = False,
        hardness: Annotated[Hardness, Form()] = Hardness.unknown,
        temperature_available: Annotated[WaterTemp, Form()] = WaterTemp.warm,
        rinse_access: Annotated[RinseAccess, Form()] = RinseAccess.running,
        spotting_history: Annotated[bool, Form()] = False,
        detergent_dose: Annotated[DoseRank, Form()] = DoseRank.normal,
        dwell_minutes: Annotated[int, Form()] = 2,
        agitation_tool: Annotated[AgitationTool, Form()] = AgitationTool.soft_sponge,
        water_temp_used: Annotated[WaterTemp, Form()] = WaterTemp.warm,
        additives_used: Annotated[list[Additive] | None, Form()] = None,
        rinse_quality: Annotated[str, Form()] = "normal",
        pre_scraped: Annotated[bool, Form()] = False,
        greasy_sponge_reused: Annotated[bool, Form()] = False,
        skin_sensitive: Annotated[bool, Form()] = False,
        child_pet_exposure: Annotated[bool, Form()] = False,
    ):
        triage = TriageRequest(
            item=ItemContext(
                label=label,
                material=material,
                food_contact=food_contact,
                scratched=scratched,
                heat_tolerance=heat_tolerance,
                abrasive_tolerance=abrasive_tolerance,
            ),
            soil=SoilContext(
                soil_class=soil_class,
                oil_level=oil_level,
                baked_on_rank=baked_on_rank,
                mineral_rank=mineral_rank,
                pigment_rank=pigment_rank,
                age_hours=age_hours,
                prior_heat=prior_heat,
                water_beads=water_beads,
                slippery_after_rinse=slippery_after_rinse,
                cloudy_or_white_film=cloudy_or_white_film,
            ),
            water=WaterContext(
                hardness=hardness,
                temperature_available=temperature_available,
                rinse_access=rinse_access,
                spotting_history=spotting_history,
            ),
            attempt=AttemptContext(
                detergent_dose=detergent_dose,
                dwell_minutes=dwell_minutes,
                agitation_tool=agitation_tool,
                water_temp_used=water_temp_used,
                additives_used=additives_used or [Additive.dish_detergent],
                rinse_quality=rinse_quality,
                pre_scraped=pre_scraped,
                greasy_sponge_reused=greasy_sponge_reused,
            ),
            skin_sensitive=skin_sensitive,
            child_pet_exposure=child_pet_exposure,
        )
        report = diagnose(triage)
        protocol = PROTOCOLS.get(report.protocol_slug or "")
        return templates.TemplateResponse(request, "report.html", {"triage": triage, "report": report, "protocol": protocol})

    @app.post("/api/analyze")
    def analyze_api(triage: TriageRequest):
        return diagnose(triage)

    @app.get("/api/samples")
    def samples_api():
        return sample_cases()

    @app.get("/api/samples/{slug}")
    def sample_api(slug: str):
        for case in sample_cases():
            if case.slug == slug:
                report = diagnose(case.request)
                return {"case": case, "report": report}
        return {"error": "sample not found", "available": [c.slug for c in sample_cases()]}

    @app.get("/protocols", response_class=HTMLResponse)
    def protocols_page(request: Request):
        return templates.TemplateResponse(request, "protocols.html", {"protocols": PROTOCOLS})

    @app.get("/health")
    def health():
        return {"status": "ok", "app": "saponin"}

    return app


app = create_app()


def cli():
    uvicorn.run("saponin.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    cli()
