CHEAT_KEYWORDS = [
    "Akrien",
    "Celestial",
    "Calestial",
    "Impact",
    "Meteor",
    "LiquidBounce",
    "Wurst",
    "Inertia",
    "Neverhook",
    "Delta",
    "Expensive",
    "Minced",
    "ThunderHack",
    "Aristois",
    "Bleachhack",
    "VenusFree",
]


def find_cheat_name(filename):
    """
    Ищет ключевое слово чита в имени файла (без учёта регистра).

    Возвращает (keyword, full_match) или (None, False), где:
      keyword    - найденное ключевое слово;
      full_match - имя файла без ".jar" полностью совпадает с читом.
    """
    filename_lower = filename.lower()

    for keyword in CHEAT_KEYWORDS:
        keyword_lower = keyword.lower()

        if keyword_lower in filename_lower:
            if '.' in filename_lower:
                stem = filename_lower.rsplit('.', 1)[0]
            else:
                stem = filename_lower

            return keyword, stem == keyword_lower

    return None, False
