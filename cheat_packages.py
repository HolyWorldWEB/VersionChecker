import re
import zipfile

# Пакеты (папки) внутри JAR, наличие которых считается читом
CHEAT_PACKAGES = [
    "baritone/",
    "ViaVersion/",
]

# Точные имена .class файлов, наличие которых считается читом
# Требуется полное совпадение имени файла в JAR (сравнение без учёта регистра)
CHEAT_CLASSES = [
    "AimAssist.class",
    "AimAssistModule.class",
    "ShiftTap.class",
    "ShiftTapModule.class",
    "AutoShiftTap.class",
    "AutoShiftTapModule.class",
    "ESP.class",
    "ESPModule.class",
    "ElytraSwap.class",
    "ElytraSwapModule.class",
    "FreeCam.class",
    "FreeCamModule.class",
]

_CHEAT_CLASSES_BY_LOWER = {class_name.lower(): class_name for class_name in CHEAT_CLASSES}


def _signature_tokens(class_name: str) -> int:
    """Количество смысловых частей в имени подписи: ESP -> 1, ESPModule -> 2"""
    stem = class_name[:-len(".class")] if class_name.endswith(".class") else class_name
    return len(re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z0-9]+", stem))


def _normalize_path(path: str) -> str:
    """Нормализация пути внутри ZIP/JAR"""
    return path.replace("\\", "/")


def scan_jar_for_cheats(jar_path: str) -> tuple[list[str], str | None]:
    """
    Сканирует оглавление JAR на наличие чит-пакетов и чит-классов.

    Возвращает (found, error):
      found - список строк с описанием найденного;
      error - описание ошибки чтения архива или None.

    Ошибка НЕ означает отсутствие чита: вызывающий код обязан
    отнести такой файл к «не удалось проверить», а не к «чисто».
    """
    found = []

    try:
        with zipfile.ZipFile(jar_path, 'r') as zf:
            for info in zf.infolist():
                name = _normalize_path(info.filename)
                lower_name = name.lower()

                # Проверка по папкам (регистр не важен для путей)
                for pkg in CHEAT_PACKAGES:
                    pkg_lower = pkg.lower()
                    if lower_name.startswith(pkg_lower) or ("/" + pkg_lower) in lower_name:
                        desc = f"Найден пакет: {pkg.rstrip('/')}"
                        if desc not in found:
                            found.append(desc)
                        break

                # Проверка по точному имени класса без учёта регистра.
                # Однословные подписи в корне JAR могут совпасть с именами
                # обфусцированных классов клиента (esp.class) и не считаются
                # признаком чита; составные подписи ловятся везде.
                if "/" in name:
                    basename = name[name.rfind("/") + 1:]
                else:
                    basename = name

                original = _CHEAT_CLASSES_BY_LOWER.get(basename.lower())
                if original is not None:
                    if _signature_tokens(original) == 1 and "/" not in name:
                        continue

                    desc = f"Найден класс: {original}"
                    if desc not in found:
                        found.append(desc)

    except zipfile.BadZipFile:
        return found, "повреждённый ZIP/JAR"
    except OSError as e:
        return found, f"ошибка доступа к файлу: {e}"
    except Exception as e:
        return found, f"ошибка чтения JAR: {e}"

    return found, None
