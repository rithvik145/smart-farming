"""Draft agronomy tables. An agronomist must review them before real farmers rely on them.

Texts are codes; the app translates them. NPK doses are kg/ha of N, P2O5, K2O.
"""
from dataclasses import dataclass

K, R, Z = "kharif", "rabi", "zaid"
ACRE_PER_HA = 2.471


@dataclass(frozen=True)
class Crop:
    seasons: tuple
    ph: tuple          # comfortable range
    temp: tuple        # comfortable mean temperature, C
    water_mm: int      # whole-season need
    days: int
    npk: tuple
    yield_t_ha: tuple
    cost: str          # low | medium | high
    soils: tuple       # preferred textures
    legume: bool = False


CROPS = {
    "rice": Crop((K, R), (5.5, 7.5), (21, 33), 1200, 125, (120, 60, 40), (3.5, 6), "high", ("clay", "loamy", "black")),
    "wheat": Crop((R,), (6.0, 8.0), (12, 25), 450, 120, (120, 60, 40), (3, 5), "medium", ("loamy", "clay", "black")),
    "maize": Crop((K, R, Z), (5.8, 7.8), (18, 32), 550, 105, (120, 60, 40), (4, 7), "medium", ("loamy", "red", "black")),
    "sorghum": Crop((K, R), (6.0, 8.5), (22, 34), 450, 110, (80, 40, 40), (2, 4), "low", ("black", "loamy", "red")),
    "pearl_millet": Crop((K, Z), (6.0, 8.3), (24, 35), 350, 85, (60, 30, 20), (1.5, 3), "low", ("sandy", "loamy", "red")),
    "finger_millet": Crop((K, R), (5.0, 8.0), (20, 31), 400, 115, (60, 30, 30), (2, 3.5), "low", ("red", "loamy", "sandy")),
    "cotton": Crop((K,), (6.0, 8.2), (21, 33), 700, 165, (120, 60, 60), (1.5, 2.5), "high", ("black", "loamy")),
    "groundnut": Crop((K, R, Z), (6.0, 7.5), (22, 32), 500, 115, (20, 40, 40), (1.5, 3), "medium", ("sandy", "red", "loamy"), True),
    "soybean": Crop((K,), (6.0, 7.5), (20, 31), 500, 100, (25, 60, 40), (1.5, 2.5), "medium", ("black", "loamy"), True),
    "sunflower": Crop((K, R, Z), (6.0, 8.0), (18, 30), 500, 95, (60, 60, 30), (1.2, 2.2), "medium", ("black", "loamy", "red")),
    "mustard": Crop((R,), (6.0, 8.0), (10, 25), 300, 115, (80, 40, 40), (1.2, 2.2), "low", ("loamy", "sandy")),
    "chickpea": Crop((R,), (6.0, 8.0), (14, 27), 280, 110, (20, 50, 20), (1.2, 2.2), "low", ("black", "loamy"), True),
    "pigeonpea": Crop((K,), (5.8, 8.0), (20, 32), 500, 165, (25, 50, 25), (1, 2), "low", ("red", "black", "loamy"), True),
    "green_gram": Crop((K, R, Z), (6.2, 7.8), (24, 34), 300, 68, (20, 40, 20), (0.7, 1.3), "low", ("loamy", "red", "sandy"), True),
    "black_gram": Crop((K, R, Z), (6.0, 7.8), (24, 34), 300, 75, (20, 40, 20), (0.7, 1.3), "low", ("black", "loamy", "clay"), True),
    "sugarcane": Crop((K, R, Z), (6.0, 8.0), (20, 34), 1900, 365, (250, 100, 120), (70, 110), "high", ("loamy", "clay", "black")),
    "potato": Crop((R,), (5.0, 7.2), (13, 24), 500, 100, (150, 80, 100), (20, 30), "high", ("sandy", "loamy")),
    "tomato": Crop((K, R, Z), (6.0, 7.3), (18, 29), 600, 125, (120, 80, 80), (25, 45), "high", ("loamy", "red", "sandy")),
    "onion": Crop((K, R), (6.0, 7.8), (15, 28), 450, 120, (100, 50, 50), (18, 30), "high", ("loamy", "red", "sandy")),
    "chilli": Crop((K, R), (6.0, 7.5), (20, 31), 700, 160, (120, 60, 60), (2, 4), "high", ("black", "loamy", "red")),
}

STAGES = ("germination", "vegetative", "flowering", "maturity", "harvest")
STAGE_ENDS = (0.10, 0.45, 0.65, 0.95)      # share of crop duration
STAGE_ENDS_BY_CROP = {"sugarcane": (0.10, 0.60, 0.75, 0.97)}
KC = {"germination": 0.45, "vegetative": 0.85, "flowering": 1.1, "maturity": 0.8, "harvest": 0.3}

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
