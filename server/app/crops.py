"""Draft crop table. An agronomist must review every figure before real farmers rely on it.

A(seasons, pH, mean temp C, water mm per season, days, N-P2O5-K2O kg/ha, yield t/ha, cost, soils, group)
P(planting season, pH, yearly mean temp C, water mm per year, years to first harvest, yield t/ha per year, cost, soils, group)
Soils: s sandy, r red, l loamy, b black, c clay. Seasons: K kharif, R rabi, Z zaid.
"""
from dataclasses import dataclass

_SOIL = {"s": "sandy", "r": "red", "l": "loamy", "b": "black", "c": "clay"}
_SEASON = {"K": "kharif", "R": "rabi", "Z": "zaid"}
_COST = {"l": "low", "m": "medium", "h": "high"}
GROUPS = ("cereal", "pulse", "oilseed", "vegetable", "fruit", "spice", "cash", "plantation", "flower", "fodder", "medicinal")


@dataclass(frozen=True)
class Crop:
    seasons: tuple     # for perennials: the best planting season; they are offered all year
    ph: tuple
    temp: tuple
    water_mm: int
    days: int          # for perennials: days to the first harvest
    npk: tuple | None  # None for perennials: the dose depends on plant age
    yield_t_ha: tuple
    cost: str
    soils: tuple
    group: str
    legume: bool = False
    leafy: bool = False      # grown for leaf, root or bulb: no flowering stage
    perennial: bool = False
    wet: bool = False        # tolerates very heavy rain
    humid: bool = False      # needs moist air, which irrigation cannot give


def A(seasons, ph, temp, water, days, npk, yld, cost, soils, group, **kw):
    return Crop(tuple(_SEASON[s] for s in seasons), ph, temp, water, days, npk, yld, _COST[cost], tuple(_SOIL[s] for s in soils), group, **kw)


def P(seasons, ph, temp, water, years, yld, cost, soils, group, **kw):
    return Crop(tuple(_SEASON[s] for s in seasons), ph, temp, water, round(years * 365), None, yld, _COST[cost],
                tuple(_SOIL[s] for s in soils), group, perennial=True, **kw)


L, V, W, H = {"legume": True}, {"leafy": True}, {"wet": True}, {"wet": True, "humid": True}

CROPS = {
    # cereals and millets
    "rice": A("KR", (5.5, 7.5), (21, 33), 1200, 125, (120, 60, 40), (3.5, 6), "h", "clb", "cereal", **W),
    "wheat": A("R", (6.0, 8.0), (12, 25), 450, 120, (120, 60, 40), (3, 5), "m", "lcb", "cereal"),
    "maize": A("KRZ", (5.8, 7.8), (18, 32), 550, 105, (120, 60, 40), (4, 7), "m", "lrb", "cereal"),
    "barley": A("R", (6.5, 8.5), (10, 23), 320, 115, (60, 30, 20), (2.5, 4), "l", "ls", "cereal"),
    "sorghum": A("KR", (6.0, 8.5), (22, 34), 450, 110, (80, 40, 40), (2, 4), "l", "blr", "cereal"),
    "pearl_millet": A("KZ", (6.0, 8.3), (24, 35), 350, 85, (60, 30, 20), (1.5, 3), "l", "slr", "cereal"),
    "finger_millet": A("KR", (5.0, 8.0), (20, 31), 400, 115, (60, 30, 30), (2, 3.5), "l", "rls", "cereal"),
    "foxtail_millet": A("KZ", (5.5, 7.8), (20, 32), 320, 85, (40, 20, 20), (1.2, 2.2), "l", "rlb", "cereal"),
    "little_millet": A("K", (5.5, 7.8), (20, 32), 320, 95, (40, 20, 20), (0.8, 1.5), "l", "rls", "cereal"),
    "kodo_millet": A("K", (5.5, 7.8), (21, 33), 400, 110, (40, 20, 20), (1, 2), "l", "rls", "cereal"),
    # pulses
    "chickpea": A("R", (6.0, 8.0), (14, 27), 280, 110, (20, 50, 20), (1.2, 2.2), "l", "bl", "pulse", **L),
    "pigeonpea": A("K", (5.8, 8.0), (20, 32), 500, 165, (25, 50, 25), (1, 2), "l", "rbl", "pulse", **L),
    "green_gram": A("KRZ", (6.2, 7.8), (24, 34), 300, 68, (20, 40, 20), (0.7, 1.3), "l", "lrs", "pulse", **L),
    "black_gram": A("KRZ", (6.0, 7.8), (24, 34), 300, 75, (20, 40, 20), (0.7, 1.3), "l", "blc", "pulse", **L),
    "lentil": A("R", (6.0, 8.0), (12, 25), 280, 115, (20, 40, 20), (0.9, 1.6), "l", "lc", "pulse", **L),
    "pea": A("R", (6.0, 7.5), (10, 22), 350, 100, (25, 60, 40), (6, 10), "m", "lc", "pulse", **L),
    "cowpea": A("KZ", (5.5, 7.5), (22, 34), 350, 75, (20, 50, 20), (0.8, 1.5), "l", "slr", "pulse", **L),
    "horse_gram": A("KR", (5.5, 8.0), (20, 32), 260, 110, (20, 30, 15), (0.5, 1), "l", "rsl", "pulse", **L),
    "moth_bean": A("K", (6.5, 8.5), (24, 36), 230, 75, (15, 30, 10), (0.4, 0.8), "l", "s", "pulse", **L),
    "kidney_bean": A("R", (5.5, 7.0), (14, 25), 400, 115, (90, 60, 30), (1.2, 2), "m", "lc", "pulse"),
    # oilseeds
    "groundnut": A("KRZ", (6.0, 7.5), (22, 32), 500, 115, (20, 40, 40), (1.5, 3), "m", "srl", "oilseed", **L),
    "soybean": A("K", (6.0, 7.5), (20, 31), 500, 100, (25, 60, 40), (1.5, 2.5), "m", "bl", "oilseed", **L),
    "sunflower": A("KRZ", (6.0, 8.0), (18, 30), 500, 95, (60, 60, 30), (1.2, 2.2), "m", "blr", "oilseed"),
    "mustard": A("R", (6.0, 8.0), (10, 25), 300, 115, (80, 40, 40), (1.2, 2.2), "l", "ls", "oilseed"),
    "sesame": A("KZ", (5.8, 8.0), (24, 34), 330, 88, (40, 20, 20), (0.5, 1), "l", "lsr", "oilseed"),
    "castor": A("K", (5.5, 8.0), (20, 32), 500, 170, (60, 40, 30), (1.2, 2.2), "l", "rsl", "oilseed"),
    "linseed": A("R", (5.5, 7.5), (12, 25), 300, 125, (60, 30, 20), (0.8, 1.4), "l", "bcl", "oilseed"),
    "safflower": A("R", (6.0, 8.3), (15, 28), 300, 130, (40, 40, 20), (0.8, 1.5), "l", "bl", "oilseed"),
    # cash crops
    "cotton": A("K", (6.0, 8.2), (21, 33), 700, 165, (120, 60, 60), (1.5, 2.5), "h", "bl", "cash"),
    "sugarcane": A("KRZ", (6.0, 8.0), (20, 34), 1900, 365, (250, 100, 120), (70, 110), "h", "lcb", "cash", **W),
    "jute": A("KZ", (5.5, 7.2), (24, 34), 700, 120, (60, 30, 30), (2, 3), "m", "lc", "cash", wet=True, leafy=True),
    "mulberry": P("K", (6.2, 7.5), (20, 29), 1000, 0.6, (25, 45), "m", "lr", "cash"),
    # vegetables
    "potato": A("R", (5.0, 7.2), (13, 24), 500, 100, (150, 80, 100), (20, 30), "h", "sl", "vegetable"),
    "tomato": A("KRZ", (6.0, 7.3), (18, 29), 600, 125, (120, 80, 80), (25, 45), "h", "lrs", "vegetable"),
    "onion": A("KR", (6.0, 7.8), (15, 28), 450, 120, (100, 50, 50), (18, 30), "h", "lrs", "vegetable", **V),
    "brinjal": A("KRZ", (5.8, 7.2), (20, 31), 600, 140, (120, 60, 60), (25, 40), "m", "lrb", "vegetable"),
    "okra": A("KZ", (6.0, 7.5), (23, 34), 450, 95, (100, 50, 50), (10, 15), "m", "lrb", "vegetable"),
    "cabbage": A("R", (5.8, 7.2), (12, 24), 400, 95, (120, 60, 60), (25, 40), "m", "lc", "vegetable", **V),
    "cauliflower": A("R", (6.0, 7.2), (12, 24), 420, 100, (120, 60, 60), (15, 25), "m", "lc", "vegetable", **V),
    "broccoli": A("R", (6.0, 7.2), (12, 22), 420, 90, (120, 60, 60), (8, 14), "h", "lc", "vegetable", **V),
    "carrot": A("R", (5.8, 7.2), (13, 24), 400, 100, (60, 50, 80), (20, 30), "m", "sl", "vegetable", **V),
    "radish": A("KRZ", (5.8, 7.3), (12, 28), 250, 48, (50, 30, 50), (15, 25), "l", "sl", "vegetable", **V),
    "beetroot": A("R", (6.0, 7.5), (12, 25), 380, 85, (70, 50, 70), (18, 28), "m", "sl", "vegetable", **V),
    "spinach": A("KRZ", (6.0, 7.8), (12, 28), 250, 45, (70, 30, 30), (8, 14), "l", "lsc", "vegetable", **V),
    "amaranth": A("KRZ", (5.5, 7.5), (22, 34), 230, 40, (60, 40, 30), (8, 14), "l", "lrs", "vegetable", **V),
    "lettuce": A("R", (6.0, 7.0), (10, 22), 280, 60, (60, 40, 40), (10, 16), "m", "ls", "vegetable", **V),
    "capsicum": A("KR", (6.0, 7.0), (16, 27), 600, 130, (150, 75, 75), (15, 30), "h", "lr", "vegetable"),
    "cucumber": A("KZ", (5.8, 7.3), (20, 32), 380, 65, (80, 50, 50), (12, 20), "m", "ls", "vegetable"),
    "bottle_gourd": A("KZ", (6.0, 7.5), (22, 34), 450, 100, (80, 40, 40), (25, 40), "m", "ls", "vegetable"),
    "bitter_gourd": A("KZ", (5.8, 7.3), (22, 33), 450, 110, (80, 40, 40), (10, 18), "m", "lsr", "vegetable"),
    "ridge_gourd": A("KZ", (6.0, 7.5), (22, 33), 430, 105, (80, 40, 40), (12, 20), "m", "ls", "vegetable"),
    "ash_gourd": A("KZ", (6.0, 7.5), (22, 33), 480, 130, (70, 40, 40), (25, 40), "l", "ls", "vegetable"),
    "pumpkin": A("KZ", (5.8, 7.5), (20, 32), 420, 110, (70, 40, 40), (20, 35), "l", "lsr", "vegetable"),
    "french_bean": A("R", (5.5, 7.0), (14, 26), 330, 65, (60, 60, 40), (8, 12), "m", "lr", "vegetable"),
    "cluster_bean": A("KZ", (6.5, 8.2), (24, 35), 300, 90, (20, 50, 25), (5, 9), "l", "sl", "vegetable", **L),
    "sweet_potato": A("KR", (5.2, 6.8), (20, 30), 450, 115, (50, 40, 80), (15, 25), "l", "slr", "vegetable", **V),
    "cassava": A("K", (4.8, 7.0), (23, 32), 900, 290, (90, 60, 100), (20, 35), "m", "rls", "vegetable", **V),
    "colocasia": A("KZ", (5.5, 7.0), (22, 32), 900, 180, (80, 50, 90), (10, 18), "m", "lc", "vegetable", wet=True, leafy=True),
    "elephant_yam": A("K", (5.5, 7.2), (23, 33), 900, 240, (100, 60, 100), (30, 45), "h", "lr", "vegetable", **V),
    "drumstick": P("K", (6.0, 8.0), (23, 32), 700, 0.7, (25, 45), "m", "rsl", "vegetable"),
    # fruits
    "watermelon": A("RZ", (5.8, 7.3), (22, 33), 420, 90, (100, 50, 60), (25, 45), "m", "sl", "fruit"),
    "muskmelon": A("RZ", (6.0, 7.5), (22, 33), 400, 90, (90, 50, 60), (15, 25), "m", "sl", "fruit"),
    "strawberry": A("R", (5.5, 6.8), (10, 23), 450, 130, (100, 80, 120), (8, 18), "h", "ls", "fruit"),
    "banana": P("K", (6.0, 7.8), (22, 31), 1700, 1.0, (35, 60), "h", "lcb", "fruit", **W),
    "mango": P("K", (5.5, 7.8), (22, 30), 900, 4, (7, 12), "m", "lr", "fruit"),
    "papaya": P("KZ", (6.0, 7.2), (22, 31), 1200, 0.9, (40, 75), "h", "ls", "fruit"),
    "guava": P("K", (5.0, 8.2), (20, 30), 900, 2.5, (15, 25), "m", "lrsb", "fruit"),
    "pomegranate": P("K", (6.0, 8.2), (20, 31), 650, 2.5, (10, 18), "h", "lrb", "fruit"),
    "grapes": P("R", (6.2, 8.0), (18, 29), 750, 2, (18, 30), "h", "lsr", "fruit"),
    "sweet_orange": P("K", (5.8, 7.6), (19, 29), 1000, 4, (12, 22), "h", "lrb", "fruit"),
    "lemon": P("K", (5.5, 7.8), (20, 30), 900, 3, (10, 20), "m", "lrb", "fruit"),
    "sapota": P("K", (6.0, 8.0), (22, 31), 1000, 4, (12, 22), "m", "lrb", "fruit"),
    "custard_apple": P("K", (5.8, 8.2), (21, 31), 650, 3.5, (5, 9), "l", "rls", "fruit"),
    "jackfruit": P("K", (5.2, 7.5), (22, 30), 1400, 6, (25, 45), "l", "lr", "fruit", **W),
    "pineapple": P("K", (4.5, 6.3), (21, 30), 1400, 1.6, (35, 60), "h", "lsr", "fruit", **W),
    "amla": P("K", (6.0, 8.8), (20, 31), 650, 4.5, (8, 15), "l", "lsr", "fruit"),
    "ber": P("K", (6.0, 9.0), (22, 32), 450, 2.5, (8, 15), "l", "slrb", "fruit"),
    "jamun": P("K", (6.0, 8.5), (21, 30), 900, 6, (6, 12), "l", "lc", "fruit"),
    "fig": P("R", (6.2, 8.0), (18, 29), 650, 2, (8, 14), "m", "lrb", "fruit"),
    "dragon_fruit": P("K", (5.5, 7.5), (21, 32), 600, 1.7, (10, 20), "h", "srl", "fruit"),
    "litchi": P("K", (5.5, 7.5), (20, 27), 1300, 6, (6, 12), "h", "l", "fruit"),
    "avocado": P("K", (5.5, 7.0), (16, 26), 1200, 4.5, (6, 12), "h", "lr", "fruit"),
    "apple": P("R", (5.5, 6.9), (7, 17), 900, 5, (8, 20), "h", "l", "fruit"),
    "pear": P("R", (5.8, 7.3), (8, 19), 900, 5, (10, 20), "h", "lc", "fruit"),
    "peach": P("R", (5.8, 7.0), (11, 21), 850, 3, (8, 15), "h", "ls", "fruit"),
    # spices
    "chilli": A("KR", (6.0, 7.5), (20, 31), 700, 160, (120, 60, 60), (2, 4), "h", "blr", "spice"),
    "turmeric": A("K", (5.0, 7.5), (21, 32), 1200, 250, (120, 60, 120), (18, 30), "h", "lrc", "spice", wet=True, leafy=True),
    "ginger": A("K", (5.3, 6.8), (20, 30), 1300, 230, (100, 50, 100), (12, 22), "h", "lr", "spice", wet=True, leafy=True),
    "garlic": A("R", (6.0, 7.8), (12, 24), 430, 135, (100, 50, 50), (6, 12), "h", "ls", "spice", **V),
    "coriander": A("R", (6.2, 8.0), (13, 26), 280, 105, (40, 30, 20), (0.8, 1.6), "l", "blr", "spice"),
    "fenugreek": A("R", (6.0, 8.0), (12, 26), 280, 110, (25, 40, 20), (1, 1.8), "l", "lb", "spice", **L),
    "cumin": A("R", (6.5, 8.5), (12, 25), 250, 110, (30, 20, 20), (0.4, 0.9), "m", "sl", "spice"),
    "fennel": A("R", (6.5, 8.2), (13, 26), 400, 170, (90, 40, 20), (1.2, 2.2), "m", "lb", "spice"),
    "black_pepper": P("K", (4.8, 6.6), (20, 29), 2000, 3.5, (0.6, 2), "h", "lrc", "spice", **H),
    "cardamom": P("K", (4.8, 6.6), (14, 25), 2000, 2.5, (0.2, 0.5), "h", "lc", "spice", **H),
    # plantation crops (coconut yield is given by weight of nuts)
    "coconut": P("K", (5.2, 8.2), (23, 31), 1500, 5, (10, 18), "m", "slr", "plantation", **W),
    "arecanut": P("K", (5.0, 7.5), (20, 31), 1800, 5.5, (1.5, 3), "h", "lrc", "plantation", **W),
    "cashew": P("K", (5.0, 7.0), (22, 31), 900, 3.5, (0.8, 2), "l", "srl", "plantation"),
    "coffee": P("K", (5.0, 6.7), (15, 26), 1600, 3.5, (0.7, 1.6), "h", "lr", "plantation", **H),
    "tea": P("K", (4.3, 5.8), (14, 26), 1700, 3, (1.8, 3), "h", "lr", "plantation", **H),
    "cocoa": P("K", (5.5, 7.3), (20, 30), 1600, 3.5, (0.8, 1.8), "m", "lc", "plantation", **W),
    "rubber": P("K", (4.3, 6.5), (22, 31), 2000, 7, (1.2, 2), "h", "lr", "plantation", **H),
    "oil_palm": P("K", (4.8, 7.5), (23, 31), 1800, 3.5, (15, 25), "h", "lc", "plantation", **W),
    # flowers
    "marigold": A("KRZ", (6.0, 7.8), (15, 30), 400, 110, (90, 60, 60), (10, 18), "m", "lrs", "flower"),
    "chrysanthemum": A("KR", (6.0, 7.2), (14, 26), 550, 150, (120, 90, 60), (10, 16), "h", "lr", "flower"),
    "rose": P("K", (6.0, 7.3), (15, 28), 1000, 0.5, (5, 10), "h", "lr", "flower"),
    "jasmine": P("K", (6.0, 7.8), (21, 31), 900, 0.8, (6, 10), "h", "lrs", "flower"),
    "tuberose": P("Z", (6.3, 7.6), (19, 30), 800, 0.4, (8, 14), "m", "ls", "flower"),
    # fodder
    "napier_grass": P("K", (5.5, 8.0), (22, 33), 1200, 0.25, (150, 300), "l", "lrb", "fodder"),
    "berseem": A("R", (6.5, 8.3), (12, 25), 650, 170, (20, 60, 20), (60, 90), "l", "lc", "fodder", legume=True, leafy=True),
    "lucerne": P("R", (6.5, 8.2), (15, 28), 1100, 0.2, (60, 100), "m", "lb", "fodder"),
    # medicinal and aromatic
    "aloe_vera": P("K", (6.5, 8.5), (20, 32), 450, 0.8, (30, 50), "l", "slr", "medicinal"),
    "ashwagandha": A("K", (7.0, 8.3), (20, 32), 350, 165, (20, 20, 15), (0.4, 0.8), "l", "srl", "medicinal"),
    "holy_basil": A("KZ", (5.8, 8.0), (20, 32), 400, 90, (70, 40, 40), (10, 18), "l", "lsr", "medicinal", **V),
    "lemongrass": P("K", (5.0, 8.2), (21, 32), 900, 0.4, (15, 30), "l", "lrs", "medicinal"),
}

# Widely grown and easy to sell: shown first when the scores are nearly equal.
COMMON = frozenset((
    "rice", "wheat", "maize", "sorghum", "pearl_millet", "finger_millet", "chickpea", "pigeonpea", "green_gram",
    "black_gram", "groundnut", "soybean", "sunflower", "mustard", "cotton", "sugarcane", "potato", "tomato", "onion",
    "okra", "brinjal", "chilli", "turmeric", "banana", "mango", "coconut"))
