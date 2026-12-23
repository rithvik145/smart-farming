"""Draft agronomy tables. An agronomist must review them before real farmers rely on them.

Texts are codes; the app translates them. NPK doses are kg/ha of N, P2O5, K2O.
"""
from .crops import COMMON, CROPS, GROUPS  # noqa: F401  (re-exported)

ACRE_PER_HA = 2.471

STAGES = ("germination", "vegetative", "flowering", "maturity", "harvest")
STAGE_ENDS = (0.10, 0.45, 0.65, 0.95)      # share of crop duration
STAGE_ENDS_BY_CROP = {"sugarcane": (0.10, 0.60, 0.75, 0.97)}
# Crops grown for leaf, root or bulb have no flowering stage.
LEAFY_STAGES, LEAFY_ENDS = ("germination", "vegetative", "bulking", "harvest"), (0.12, 0.55, 0.95)
PERENNIAL_STAGES = ("establishing", "bearing")
KC = {"establishing": 0.6, "bearing": 0.8, "bulking": 0.95, "germination": 0.45, "vegetative": 0.85, "flowering": 1.1, "maturity": 0.8, "harvest": 0.3}

# Water the root zone can lose before the crop suffers (mm).
SOIL_RAW_MM = {"sandy": 22, "red": 32, "loamy": 42, "black": 55, "clay": 55, "unknown": 38}
IRRIGATION_EFFICIENCY = {"canal": 0.6, "borewell": 0.7, "drip": 0.9}
# Irrigation a source can typically deliver in one season (mm).
SOURCE_MM = {"rainfed": 0, "borewell": 650, "drip": 850, "canal": 1300}

# Soil test classes: (low below, high above). N, P, K in kg/ha, OC in %.
LEVELS = {"n": (280, 560), "p": (10, 25), "k": (110, 280), "oc": (0.5, 0.75)}


def level(name, value):
    if value is None:
        return None
    lo, hi = LEVELS[name]
    return "low" if value < lo else "high" if value > hi else "medium"


ISSUES = (
    "healthy", "leaf_spot", "blight", "blast", "rust", "powdery_mildew", "downy_mildew",
    "bacterial_disease", "wilt_root_rot", "virus", "sucking_pests", "caterpillar_borer", "mites",
    "nitrogen_deficiency", "phosphorus_deficiency", "potassium_deficiency", "zinc_iron_deficiency",
    "water_stress", "waterlogging", "heat_stress", "other", "unclear",
)
SEVERITIES = ("healthy", "mild", "moderate", "critical")

# organic: action codes the app translates.
# chemical: only shown for the listed crops ("*" = any); otherwise the app says to ask the KVK.
TREATMENTS = {
    "healthy": {"organic": ["keep_watching"]},
    "leaf_spot": {"organic": ["remove_leaves", "no_overhead_water", "neem_spray"],
                  "chemical": {"crops": ("groundnut", "potato", "tomato"), "name": "Mancozeb 75% WP", "dose": "2 g / L"}},
    "blight": {"organic": ["remove_leaves", "no_overhead_water", "improve_airflow"],
               "chemical": {"crops": ("potato", "tomato"), "name": "Mancozeb 75% WP", "dose": "2 g / L"}},
    "blast": {"organic": ["stop_nitrogen", "remove_leaves"],
              "chemical": {"crops": ("rice",), "name": "Isoprothiolane 40% EC", "dose": "1.5 ml / L"}},
    "rust": {"organic": ["remove_leaves", "improve_airflow"],
             "chemical": {"crops": ("wheat",), "name": "Propiconazole 25% EC", "dose": "1 ml / L"}},
    "powdery_mildew": {"organic": ["remove_leaves", "improve_airflow", "neem_spray"],
                       "chemical": {"crops": ("wheat",), "name": "Sulphur 80% WP", "dose": "2.5 g / L"}},
    "downy_mildew": {"organic": ["remove_leaves", "improve_drainage", "improve_airflow"],
                     "chemical": {"crops": ("pearl_millet", "mustard"), "name": "Metalaxyl 8% + Mancozeb 64% WP", "dose": "2.5 g / L"}},
    "bacterial_disease": {"organic": ["remove_leaves", "stop_nitrogen", "improve_drainage"]},
    "wilt_root_rot": {"organic": ["remove_plants", "improve_drainage", "trichoderma"]},
    "virus": {"organic": ["remove_plants", "sticky_traps", "neem_spray"]},
    "sucking_pests": {"organic": ["sticky_traps", "neem_spray"],
                      "chemical": {"crops": ("cotton", "rice", "tomato", "chilli"), "name": "Imidacloprid 17.8% SL", "dose": "0.25 ml / L"}},
    "caterpillar_borer": {"organic": ["hand_pick", "pheromone_traps", "neem_spray"],
                          "chemical": {"crops": ("cotton", "chilli", "pigeonpea", "chickpea"), "name": "Emamectin benzoate 5% SG", "dose": "0.4 g / L"}},
    "mites": {"organic": ["wash_leaves", "neem_spray"],
              "chemical": {"crops": ("chilli",), "name": "Spiromesifen 22.9% SC", "dose": "0.8 ml / L"}},
    "nitrogen_deficiency": {"organic": ["add_compost"], "chemical": {"crops": ("*",), "name": "Urea (2%)", "dose": "20 g / L"}},
    "phosphorus_deficiency": {"organic": ["add_compost"], "chemical": {"crops": ("*",), "name": "DAP (2%)", "dose": "20 g / L"}},
    "potassium_deficiency": {"organic": ["add_compost"], "chemical": {"crops": ("*",), "name": "Potassium nitrate (1%)", "dose": "10 g / L"}},
    "zinc_iron_deficiency": {"organic": ["add_compost"]},
    "water_stress": {"organic": ["irrigate_soon", "mulch"]},
    "waterlogging": {"organic": ["improve_drainage", "stop_irrigation"]},
    "heat_stress": {"organic": ["irrigate_evening", "mulch"]},
    "other": {"organic": ["ask_kvk"]},
    "unclear": {"organic": ["retake_photo"]},
}
MIN_CONFIDENCE_FOR_CHEMICAL = 60


def treatment_for(issue, crop, severity, confidence):
    """Advice for one diagnosis. Doses come only from the table above."""
    t = TREATMENTS.get(issue, TREATMENTS["other"])
    out = {"organic": list(t["organic"]), "chemical": None, "ask_kvk": False}
    if issue in ("healthy", "unclear"):
        return out
    chem = t.get("chemical")
    sure = confidence >= MIN_CONFIDENCE_FOR_CHEMICAL
    if chem and sure and severity != "healthy" and ("*" in chem["crops"] or crop in chem["crops"]):
        out["chemical"] = {"name": chem["name"], "dose": chem["dose"]}
    out["ask_kvk"] = out["chemical"] is None or severity == "critical" or not sure
    return out
