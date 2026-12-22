"""Таблицы из книги О. Орлова «Кораблики и солдатики» (1989), раздел «Морская баталия»."""
from dataclasses import dataclass

# Направления: 0=С, 1=СВ, 2=В, 3=ЮВ, 4=Ю, 5=ЮЗ, 6=З, 7=СЗ  (y растёт вниз, север = вверх)
DIRS = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]

FRESH, CALM, STORM = "fresh", "calm", "storm"

HIT_CHANCE = 1 / 3          # зелёные дуги вертушки занимают треть окружности
HIT_ARC_DEG = 60            # две дуги по 60° (центр — С и Ю)
SHIPS_PER_CELL = 2
PORT_CAPACITY = 6
ROYAL_HOLD_TURNS = 3
FORT_REPAIR_CREW = 3
FORT_REPAIR_PER_TURN = 2


@dataclass(frozen=True)
class ShipType:
    key: str
    name_ru: str
    name_en: str
    guns: int
    count: int
    fresh: int      # клеток при попутном свежем ветре
    calm: int       # клеток в штиль (0 — не ходит; >0 — вёсла или пар)
    storm: int      # на сколько клеток сносит буря
    shots: int      # выстрелов за ход
    range: int      # дальность стрельбы, клеток
    hp: int         # пробоин до потопления
    masts: int = 3
    steam: bool = False
    oars: bool = False


SHIP_TYPES = [
    ShipType("line100", "Линейный трёхдечный", "Three-decker", 100, 2, 5, 0, 3, 3, 6, 7, masts=3),
    ShipType("line60", "Линейный двухдечный", "Two-decker", 60, 4, 5, 0, 3, 2, 5, 5, masts=3),
    ShipType("frigate", "Парусный фрегат", "Sail frigate", 40, 3, 6, 0, 2, 1, 5, 4, masts=3),
    ShipType("brig", "Бриг", "Brig", 14, 5, 5, 1, 2, 1, 3, 3, masts=2, oars=True),
    ShipType("tender", "Тендер", "Tender", 8, 2, 6, 1, 2, 1, 1, 2, masts=1, oars=True),
    ShipType("galleon", "Галеон", "Galleon", 30, 3, 4, 0, 3, 2, 3, 3, masts=3),
    ShipType("galley", "Галера", "Galley", 8, 4, 5, 3, 1, 1, 3, 3, masts=2, oars=True),
    ShipType("ironclad", "Паровая броненосная батарея", "Steam ironclad battery", 40, 1, 4, 2, 2, 3, 6, 5, masts=2, steam=True),
    ShipType("sfrigate", "Паровой фрегат", "Steam frigate", 30, 1, 6, 4, 1, 1, 3, 4, masts=3, steam=True),
    ShipType("corvette", "Паровой корвет", "Steam corvette", 20, 1, 6, 4, 1, 1, 3, 3, masts=2, steam=True),
    ShipType("steamer", "Пароход", "Paddle steamer", 10, 1, 5, 2, 2, 1, 3, 3, masts=2, steam=True),
    ShipType("monitor", "Монитор", "Monitor", 2, 1, 3, 2, 3, 1, 3, 3, masts=0, steam=True),
]
TYPES = {t.key: t for t in SHIP_TYPES}
assert sum(t.count for t in SHIP_TYPES) == 28


@dataclass(frozen=True)
class FortType:
    key: str
    shots: int
    range: int
    hp: int


FORT_TYPES = {
    1: FortType("first", 3, 5, 7),   # форт первой линии
    2: FortType("second", 2, 4, 5),  # форт второй линии
}

# Раскладка флота по портам при начале игры: 3 форта I линии по 4, два форта II линии по 5, один — 6
START_LAYOUT = {1: [4, 4, 4], 2: [5, 5, 6]}

SHIP_NAMES = [
    ("Суворов", "Suvorov"), ("Багратион", "Bagration"), ("Очаков", "Ochakov"),
    ("Летучий Голландец", "Flying Dutchman"), ("Ягуар", "Jaguar"), ("Титаник", "Titanic"),
    ("Ласточка", "Swallow"), ("Чёрный Принц", "Black Prince"), ("Меркурий", "Mercury"),
    ("Бастинда", "Bastinda"), ("Голиаф", "Goliath"), ("Азов", "Azov"), ("Паллада", "Pallada"),
    ("Надежда", "Nadezhda"), ("Нева", "Neva"), ("Варяг", "Varyag"), ("Буйный", "Wild"),
    ("Стремительный", "Swift"), ("Альбатрос", "Albatross"), ("Кракен", "Kraken"),
    ("Святой Пётр", "St. Peter"), ("Орёл", "Eagle"), ("Мирный", "Mirny"), ("Восток", "Vostok"),
    ("Победа", "Victory"), ("Слава", "Glory"), ("Гром", "Thunder"), ("Молния", "Lightning"),
    ("Барракуда", "Barracuda"), ("Дельфин", "Dolphin"), ("Морж", "Walrus"), ("Тайфун", "Typhoon"),
    ("Сирена", "Siren"), ("Пеликан", "Pelican"), ("Кит", "Whale"), ("Рында", "Rynda"),
    ("Бриз", "Breeze"), ("Ураган", "Hurricane"), ("Скат", "Ray"), ("Нептун", "Neptune"),
    ("Тритон", "Triton"), ("Медуза", "Medusa"), ("Фортуна", "Fortuna"), ("Аврора", "Aurora"),
    ("Диана", "Diana"), ("Беркут", "Golden Eagle"), ("Сокол", "Falcon"), ("Чайка", "Seagull"),
    ("Буревестник", "Petrel"), ("Кондор", "Condor"), ("Секира", "Axe"), ("Клинок", "Blade"),
    ("Якорь", "Anchor"), ("Компас", "Compass"), ("Штурвал", "Helm"), ("Магеллан", "Magellan"),
]


def wind_angle_steps(move_dir: int, wind_dir: int) -> int:
    """Сколько шагов по 45° между курсом и направлением ветра (0..4)."""
    d = abs(move_dir - wind_dir) % 8
    return min(d, 8 - d)


def fresh_distance(t: ShipType, move_dir: int, wind_dir: int) -> int:
    """Дальность хода при свежем ветре: −1 клетка за каждые 45° от попутного (стр. 11)."""
    return max(t.fresh - wind_angle_steps(move_dir, wind_dir), 0)


def spin_to_wind(angle: float):
    """Угол стрелки (0..360, 0 = север, по часовой) → (направление, сила).
    Каждый сектор 45° делится на три равные части: синяя, белая, красная."""
    a = (angle + 22.5) % 360
    d = int(a // 45)
    part = int((a - d * 45) // 15)
    return d, (FRESH, CALM, STORM)[min(part, 2)]


def spin_is_hit(angle: float) -> bool:
    """Попадание — если стрелка указывает на одну из двух зелёных дуг (вокруг С и Ю)."""
    a = angle % 360
    half = HIT_ARC_DEG / 2
    return a <= half or a >= 360 - half or abs(a - 180) <= half


# Корабли Королевского флота Великобритании XVIII–XIX веков — для флота компьютерного противника.
# Подобраны по классу корабля.
BRITISH_NAMES = {
    "line100": ["Victory", "Royal Sovereign", "Britannia", "Hibernia", "Queen Charlotte", "Royal George",
                "Caledonia", "Prince of Wales", "Ville de Paris", "Howe"],
    "line60": ["Bellerophon", "Agamemnon", "Ajax", "Orion", "Leviathan", "Conqueror", "Revenge", "Mars",
               "Colossus", "Achilles", "Defence", "Thunderer", "Minotaur", "Swiftsure", "Tonnant", "Spartiate",
               "Goliath", "Culloden", "Zealous", "Audacious", "Bellona", "Superb"],
    "frigate": ["Shannon", "Indefatigable", "Euryalus", "Naiad", "Phoebe", "Sirius", "Amazon", "Lively",
                "Pallas", "Arethusa", "Unicorn", "Surprise"],
    "brig": ["Beagle", "Cruizer", "Snake", "Badger", "Pelican", "Sparrowhawk", "Alert", "Racehorse",
             "Kingfisher", "Penguin", "Avon", "Reindeer"],
    "tender": ["Pickle", "Entreprenante", "Speedy", "Nimble", "Active", "Lady Nelson"],
    "galleon": ["Bounty", "Endeavour", "Resolution", "Discovery", "Adventure", "Investigator"],
    "galley": ["Bloodhound", "Spitfire", "Viper", "Wolf", "Hasty", "Firefly", "Mosquito", "Scorpion"],
    "ironclad": ["Erebus", "Terror", "Glatton", "Thunder", "Trusty", "Aetna"],
    "sfrigate": ["Terrible", "Warrior", "Black Prince", "Imperieuse", "Retribution"],
    "corvette": ["Challenger", "Encounter", "Esk", "Racer", "Pylades"],
    "steamer": ["Comet", "Lightning", "Sphinx", "Gorgon", "Driver"],
    "monitor": ["Cerberus", "Devastation", "Magdala", "Abyssinia", "Hotspur"],
}

# Русские названия британских кораблей — в том виде, как их пишут в исторической литературе
BRITISH_NAMES_RU = {
    "Victory": "Виктори",
    "Royal Sovereign": "Ройял Соверен",
    "Britannia": "Британия",
    "Hibernia": "Хиберния",
    "Queen Charlotte": "Куин Шарлотт",
    "Royal George": "Ройял Джордж",
    "Caledonia": "Каледония",
    "Prince of Wales": "Принс оф Уэльс",
    "Ville de Paris": "Виль де Пари",
    "Howe": "Хоу",
    "Bellerophon": "Беллерофон",
    "Agamemnon": "Агамемнон",
    "Ajax": "Аякс",
    "Orion": "Орион",
    "Leviathan": "Левиафан",
    "Conqueror": "Конкерор",
    "Revenge": "Ривендж",
    "Mars": "Марс",
    "Colossus": "Колосс",
    "Achilles": "Ахиллес",
    "Defence": "Дифенс",
    "Thunderer": "Тандерер",
    "Minotaur": "Минотавр",
    "Swiftsure": "Свифтшур",
    "Tonnant": "Тоннан",
    "Spartiate": "Спартиат",
    "Goliath": "Голиаф",
    "Culloden": "Каллоден",
    "Zealous": "Зилес",
    "Audacious": "Одейшес",
    "Bellona": "Беллона",
    "Superb": "Суперб",
    "Shannon": "Шеннон",
    "Indefatigable": "Индефатигебл",
    "Euryalus": "Эвриал",
    "Naiad": "Наяда",
    "Phoebe": "Феба",
    "Sirius": "Сириус",
    "Amazon": "Амазон",
    "Lively": "Лайвли",
    "Pallas": "Паллада",
    "Arethusa": "Аретуза",
    "Unicorn": "Юникорн",
    "Surprise": "Сюрприз",
    "Beagle": "Бигль",
    "Cruizer": "Крузер",
    "Snake": "Снейк",
    "Badger": "Беджер",
    "Pelican": "Пеликан",
    "Sparrowhawk": "Спэрроухок",
    "Alert": "Алерт",
    "Racehorse": "Рейсхорс",
    "Kingfisher": "Кингфишер",
    "Penguin": "Пингвин",
    "Avon": "Эйвон",
    "Reindeer": "Рейндир",
    "Pickle": "Пикл",
    "Entreprenante": "Антрепренант",
    "Speedy": "Спиди",
    "Nimble": "Нимбл",
    "Active": "Эктив",
    "Lady Nelson": "Леди Нельсон",
    "Bounty": "Баунти",
    "Endeavour": "Индевор",
    "Resolution": "Резолюшн",
    "Discovery": "Дискавери",
    "Adventure": "Эдвенчер",
    "Investigator": "Инвестигейтор",
    "Bloodhound": "Бладхаунд",
    "Spitfire": "Спитфайр",
    "Viper": "Вайпер",
    "Wolf": "Вулф",
    "Hasty": "Хэсти",
    "Firefly": "Файрфлай",
    "Mosquito": "Москито",
    "Scorpion": "Скорпион",
    "Erebus": "Эребус",
    "Terror": "Террор",
    "Glatton": "Глаттон",
    "Thunder": "Тандер",
    "Trusty": "Трасти",
    "Aetna": "Этна",
    "Terrible": "Террибл",
    "Warrior": "Уорриор",
    "Black Prince": "Блэк Принс",
    "Imperieuse": "Имперьёз",
    "Retribution": "Ретрибьюшн",
    "Challenger": "Челленджер",
    "Encounter": "Энкаунтер",
    "Esk": "Эск",
    "Racer": "Рейсер",
    "Pylades": "Пилад",
    "Comet": "Комета",
    "Lightning": "Лайтнинг",
    "Sphinx": "Сфинкс",
    "Gorgon": "Горгона",
    "Driver": "Драйвер",
    "Cerberus": "Цербер",
    "Devastation": "Девастейшн",
    "Magdala": "Магдала",
    "Abyssinia": "Абиссиния",
    "Hotspur": "Хотспур",
}
