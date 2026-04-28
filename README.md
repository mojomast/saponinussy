# Saponin

Saponin is a local-first FastAPI web app that turns household dishwashing failures into deterministic surfactant-chemistry mechanism cards. Instead of recommending brands or vague "more soap" advice, it asks about the item, surface material, soil, water, and failed attempt, then identifies the likely missing mechanism: wetting, emulsification, fat softening, dwell time, mechanical shear, mineral-film removal, rinse threshold, redeposition control, or material safety.

The app runs entirely on your machine. It uses no external APIs, no account system, no camera/barcode features, and no product marketplace.

## What it does

- Diagnoses common dish-scale failures such as greasy pans, tomato-stained plastic, cloudy glassware, blender gaskets, sink film, and range-filter grease.
- Distinguishes "not enough surfactant/emulsification" from "too much detergent left behind" using dose, rinse access, hard-water signs, and slippery-film clues.
- Scores mechanism risks: wetting, emulsification, viscosity, mineral film, redeposition, detergent residue, polymerized film, material risk, and chemical risk.
- Generates a safe next step and a one-variable trial so you can change temperature, dwell, detergent dose, shear, rinse, or pre-scraping without confounding everything at once.
- Provides reusable protocols for tomato containers, greasy pans, cloudy glass, blender gaskets, and range filters.
- Includes guardrails for bleach/ammonia/acids, unknown chemical mixing, nonstick coatings, cast iron, aluminum, stone, wood, plastic/rubber, skin sensitivity, and child/pet exposure.

## Safety scope

Saponin is a household cleaning education aid, not a disinfection calculator or hazardous-chemical recipe source. It does not invent product-specific dilution ratios and it does not claim to sanitize baby bottles, medical items, or pathogen-contaminated surfaces. Always follow product labels and authoritative safety guidance. If fumes, burns, respiratory irritation, or accidental chemical mixing occur, stop cleaning and follow poison-control/emergency guidance.

Hard stops built into the app include:

- Never mix bleach with vinegar/acids.
- Never mix bleach with ammonia.
- Do not combine unknown cleaners with bleach, acids, ammonia, or degreasers.
- Avoid abrasive pads on nonstick coatings.
- Avoid long water soaks for cast iron and wood.
- Avoid acids on stone and strong acid/alkaline routes on aluminum unless manufacturer guidance permits them.

## Installation

From the project directory:

```bash
cd ~/builds/saponin
python3 -m venv .venv
.venv/bin/pip install -e . pytest
```

For development extras you can also run:

```bash
.venv/bin/pip install -e ".[dev]"
```

## Running the web app

```bash
cd ~/builds/saponin
.venv/bin/saponin
```

Or with uvicorn directly:

```bash
.venv/bin/uvicorn saponin.main:app --host 127.0.0.1 --port 8000
```

Then open <http://127.0.0.1:8000/>.

## Usage

1. Choose the item and material: stainless pan, nonstick pan, cast iron, aluminum, glass, plastic, silicone/rubber, wood, stone, ceramic, or unknown.
2. Choose the soil: fresh oil, cooled fat, polymerized oil, starch, protein, tomato-oil pigment, tannin, dairy, soap scum, hard-water spots, sugar, spice paste, burnt carbon, or mixed residue.
3. Enter water context: hardness, temperature available, rinse access, and spotting history.
4. Describe the failed attempt: detergent dose, dwell minutes, tool, water temperature, additives, rinse quality, pre-scraping, and sponge reuse.
5. Review the mechanism card: primary diagnosis, missing mechanisms, safe next step, why the attempt failed, one-variable trial, scores, warnings, and protocol when applicable.

## API endpoints

- `GET /` — mobile-friendly triage form.
- `POST /analyze` — HTML mechanism card from form data.
- `POST /api/analyze` — JSON request/response for deterministic analysis.
- `GET /api/samples` — built-in sample cases.
- `GET /api/samples/{slug}` — sample case plus generated report.
- `GET /protocols` — printable recurring household protocols.
- `GET /health` — smoke-test endpoint.

### Minimal API example

```bash
curl -X POST http://127.0.0.1:8000/api/analyze \
  -H 'content-type: application/json' \
  -d '{
    "item": {"label": "stainless skillet", "material": "stainless_steel"},
    "soil": {"soil_class": "cooled_fat", "oil_level": 5},
    "water": {"hardness": "moderate", "temperature_available": "warm"},
    "attempt": {"detergent_dose": "normal", "water_temp_used": "cold", "pre_scraped": false, "greasy_sponge_reused": true}
  }'
```

## Example scenarios

### Greasy pan washed with cold water

Likely diagnosis: emulsification deficit, fat viscosity/softening limit, and redeposition. Saponin recommends scraping bulk grease, using warm detergent dwell, switching to a clean sponge/brush, applying shear, and rinsing thoroughly.

### Orange tomato-oil plastic container

Likely diagnosis: wetting failure plus pigment/oil retention in scratched hydrophobic plastic. The app recommends warm detergent soak and agitation, but warns that deeply scratched food-contact plastic may need retirement if stains or odors persist.

### Cloudy glass in hard water

Likely diagnosis: mineral or soap-scum film, sometimes combined with over-detergent residue. The app explains why adding more detergent may worsen slickness and suggests improved running-water rinse and a mild-acid spot test only on acid-safe glass.

### Blender gasket with smoothie residue

Likely diagnosis: insufficient wetting, dwell, and crevice shear. The app suggests disassembly if manufacturer-approved, warm detergent dwell, a small brush, thorough rinse, and complete drying without unsafe bleach/ammonia mixing.

### Range filter with baked-on grease

Likely diagnosis: polymerized oil film. The app suggests ventilation, gloves, prewiping, material-safe warm detergent/degreasing dwell, gentle brushing, and repeated mild cycles rather than mixing stronger chemicals.

## Tests

Run the test suite with:

```bash
cd ~/builds/saponin
.venv/bin/pytest tests/ -q
```

The suite includes more than 20 pytest tests covering the domain scoring engine, safety guardrails, protocols, JSON APIs, HTML routes, sample fixtures, and smoke behavior.

## Project structure

```text
src/saponin/main.py          FastAPI app factory, routes, CLI
src/saponin/models.py        Pydantic domain models and enums
src/saponin/engine.py        Deterministic scoring, diagnosis, protocols, samples
src/saponin/templates/       Jinja pages for form, report, protocols
src/saponin/static/style.css Mobile-first CSS
tests/                       pytest route and domain tests
```
