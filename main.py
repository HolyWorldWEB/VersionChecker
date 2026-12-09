import os
import sys
import hashlib
import zipfile
import datetime
import time
from collections import defaultdict

# Импорт баз данных
from hashes import MINECRAFT_HASHES
from cheat_names import find_cheat_name
from cheat_packages import scan_jar_for_cheats

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except (AttributeError, OSError):
        pass


def clear_screen():
    """Очистка экрана в консоли"""
    os.system('cls' if os.name == 'nt' else 'clear')


def main_menu():
    """Главное меню для выбора программы"""
    print(" ╔══════════════════════════════════════════════════╗")
    print(" ║             Minecraft Version Checker            ║")
    print(" ╠══════════════════════════════════════════════════╣")
    print(" ║ 1. Проверка обычных версий                       ║")
    print(" ║ 2. Проверка LabyMod версий                       ║")
    print(" ║ 3. Выход                                         ║")
    print(" ╚══════════════════════════════════════════════════╝")
    choice = input("Выберите программу (1-3): ").strip()
    return choice


class MinecraftHashChecker:
    def __init__(self):
        self.reference_hashes = MINECRAFT_HASHES.copy()

    def find_minecraft_installations(self):
        """Поиск установок Minecraft"""
        possible_paths = [
            os.path.join(os.environ.get('APPDATA', ''), '.minecraft'),
            os.path.join(os.environ.get('APPDATA', ''), '.tlauncher', 'legacy', 'Minecraft', 'game'),
            os.path.join(os.environ.get('APPDATA', ''), '.tlauncher'),
            os.path.join(os.environ.get('APPDATA', ''), 'MultiMC', 'instances'),
            os.path.join(os.environ.get('APPDATA', ''), 'ATLauncher'),
            os.path.join(os.environ.get('APPDATA', ''), '.hmcl'),
            os.path.join(os.environ.get('APPDATA', ''), '.technic'),
            os.path.join(os.environ.get('APPDATA', ''), 'CurseForge', 'Games', 'Minecraft'),
        ]

        found_paths = []

        for path in possible_paths:
            if os.path.isdir(path):
                found_paths.append(path)
                print(f"✅ Найден: {path}")

        return found_paths

    def calculate_file_hash(self, filepath):
        """Вычисление SHA256 хеша файла"""
        hash_func = hashlib.sha256()

        try:
            with open(filepath, 'rb') as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    hash_func.update(chunk)

            return hash_func.hexdigest().upper()

        except OSError as e:
            print(f"    ⚠️ Ошибка чтения файла {filepath}: {e}")
            return None

    def check_installation(self, minecraft_path):
        """Поиск JAR файлов в установке Minecraft"""
        jar_files = []

        # Возможные пути к папке versions
        possible_version_paths = [
            os.path.join(minecraft_path, "versions"),
            os.path.join(minecraft_path, "minecraft", "versions"),
            os.path.join(minecraft_path, ".minecraft", "versions"),
            os.path.join(minecraft_path, "game", "versions"),
        ]

        versions_path = None

        for possible_path in possible_version_paths:
            if os.path.exists(possible_path):
                versions_path = possible_path
                break

        # Если не нашли — ищем рекурсивно
        if not versions_path:
            for root, dirs, files in os.walk(minecraft_path):
                if "versions" in dirs:
                    versions_path = os.path.join(root, "versions")
                    break

        # Если всё ещё не нашли — ищем все JAR в папке
        if not versions_path:
            for root, dirs, files in os.walk(minecraft_path):
                for file in files:
                    if file.lower().endswith('.jar'):
                        jar_files.append(os.path.join(root, file))

            return jar_files

        # Ищем JAR в папках версий
        if os.path.exists(versions_path):
            try:
                version_folders = [
                    d for d in os.listdir(versions_path)
                    if os.path.isdir(os.path.join(versions_path, d))
                ]

                for folder in version_folders:
                    folder_path = os.path.join(versions_path, folder)

                    for file in os.listdir(folder_path):
                        if file.lower().endswith('.jar'):
                            jar_files.append(os.path.join(folder_path, file))

            except Exception as e:
                print(f"  ⚠️ Ошибка чтения папки версий: {e}")

        return jar_files

    def check_jar(self, jar_path):
        """
        Полная проверка одного JAR файла.

        Возвращает (status, lines), где status:
          clean    - хеш совпал с эталонным;
          mismatch - имя известно, хеш не совпал;
          unknown  - имя неизвестно, признаки чита не найдены;
          cheat    - чит (по имени или содержимому);
          error    - файл не удалось прочитать или проверить.
        """
        jar_name = os.path.basename(jar_path)

        keyword, full_match = find_cheat_name(jar_name)

        if keyword is not None:
            if full_match:
                return "cheat", [f"    ❌ ЧИТ: {jar_name}"]

            return "cheat", [f"    ❌ ЧИТ: {jar_name} (найдено: {keyword})"]

        # Проверка по эталонному хешу
        if jar_name in self.reference_hashes:
            expected_hash = self.reference_hashes[jar_name]
            actual_hash = self.calculate_file_hash(jar_path)

            if actual_hash is None:
                return "error", [f"    ⚠️ ОШИБКА: {jar_name} (не удалось прочитать файл)"]

            if actual_hash == expected_hash:
                return "clean", [f"    ✅ {jar_name}"]

            deep_kind, deep_details = self.deep_scan_jar(jar_path)

            if deep_kind == "cheat":
                lines = [f"    ❌ ЧИТ: {jar_name} (хеш не совпадает)"]
                lines.extend(deep_details)
                return "cheat", lines

            return "mismatch", [f"    ❌ {jar_name} (хеш не совпадает)"]

        # Неизвестное имя — глубокий скан содержимого
        deep_kind, deep_details = self.deep_scan_jar(jar_path)

        if deep_kind == "cheat":
            lines = [f"    ❌ ЧИТ: {jar_name}"]
            lines.extend(deep_details)
            return "cheat", lines

        if deep_kind == "error":
            return "error", [f"    ⚠️ НЕ УДАЛОСЬ ПРОВЕРИТЬ: {jar_name} ({deep_details[0]})"]

        return "unknown", [f"    ⚠️ НЕИЗВЕСТНО: {jar_name}"]

    def deep_scan_jar(self, jar_path):
        """
        Глубокий скан содержимого JAR: чит-пакеты и чит-классы.

        Возвращает (kind, details), где kind:
          cheat   - найдены признаки чита;
          unknown - признаков нет;
          error   - архив повреждён или недоступен, результат неполный.

        details — строки с найденными признаками (без заголовка).
        """
        found, error = scan_jar_for_cheats(jar_path)

        details = [f"       📦 {item}" for item in found]

        if found:
            return "cheat", details

        if error:
            return "error", [error]

        return "unknown", []


def new_totals():
    """Пустые счётчики проверки JAR"""
    return {
        "total": 0,
        "clean": 0,
        "mismatch": 0,
        "unknown": 0,
        "cheat": 0,
        "error": 0,
    }


def add_totals(totals, extra):
    """Добавляет счётчики extra в totals"""
    for key in totals:
        totals[key] += extra[key]


def scan_jar_collection(checker, jar_files):
    """
    Проверяет список JAR файлов и печатает результаты.
    Возвращает счётчики (см. new_totals).
    """
    totals = new_totals()

    for jar_path in jar_files:
        totals["total"] += 1

        status, lines = checker.check_jar(jar_path)

        for line in lines:
            print(line)

        totals[status] += 1

    return totals


def print_jar_summary(totals, paths_label, paths_count):
    """Итоговый отчет по проверке JAR (режимы 1 и 59)"""
    print("\n" + "=" * 60)
    print("ИТОГОВЫЙ ОТЧЕТ")
    print("=" * 60)
    print(f"{paths_label}: {paths_count}")
    print(f"Проверено файлов: {totals['total']}")
    print(f"✅ Чистых: {totals['clean']}")
    print(f"❌ Не совпадает хеш: {totals['mismatch']}")
    print(f"⚠️ Неизвестных версий: {totals['unknown']}")
    print(f"⚠️ Ошибок проверки: {totals['error']}")

    if totals["cheat"] > 0:
        print(f"🚫 ОБНАРУЖЕНО ЧИТОВ: {totals['cheat']}")

    print("=" * 60)


def check_jar_file(jar_path):
    """
    Проверяет JAR файл LabyMod только по времени
    компиляции/модификации .class файлов.

    Возвращает (status, message), где status:
      clean      - отклонений по датам не найдено;
      suspicious - найдены классы с датами вне основной группы;
      error      - файл не удалось проверить (ошибка/нет классов).
    """

    try:
        with zipfile.ZipFile(jar_path, 'r') as jar:
            class_files = []

            for entry in jar.infolist():
                if not entry.filename.endswith('.class'):
                    continue

                try:
                    mod_time = datetime.datetime(*entry.date_time)
                except (ValueError, OverflowError):
                    return ("error", f"❌ Некорректная дата у {entry.filename}")

                class_files.append((entry.filename, mod_time))

            if not class_files:
                return ("error", "❌ Нет классов для проверки")

            # Группируем классы по времени до минуты
            time_groups = defaultdict(list)

            for filename, file_time in class_files:
                time_key = file_time.replace(second=0, microsecond=0)
                time_groups[time_key].append(filename)

            if not time_groups:
                return ("error", "❌ Не удалось проанализировать время")

            # Находим основную группу —
            # время, в которое собрано большинство классов
            main_group_time = max(time_groups.items(), key=lambda x: len(x[1]))[0]

            # Ищем классы, которые отличаются
            # от основной группы более чем на 1 минуту
            suspicious = []

            for filename, file_time in class_files:
                time_diff = abs((file_time - main_group_time).total_seconds())

                if time_diff > 60:
                    suspicious.append(filename)

            total = len(class_files)
            suspicious_count = len(suspicious)

            if suspicious_count == 0:
                return ("clean", "✅ Чисто")

            result = (
                f"⚠️ Подозрительно: "
                f"{suspicious_count} из {total} классов\n"
            )

            for i, class_name in enumerate(suspicious[:10], 1):
                result += f"   {i}. {class_name}\n"

            if len(suspicious) > 10:
                result += (
                    f"   ... и еще "
                    f"{len(suspicious) - 10}\n"
                )

            return ("suspicious", result.strip())

    except zipfile.BadZipFile:
        return ("error", "❌ Повреждённый JAR (ZIP)")
    except OSError as e:
        return ("error", f"❌ Ошибка доступа к файлу: {e}")
    except Exception as e:
        return ("error", f"❌ Ошибка при проверке: {e}")


def find_labymod_jars():
    """Ищет JAR файлы LabyMod"""

    appdata = os.getenv('APPDATA')

    if not appdata:
        return []

    versions_paths = [
        os.path.join(appdata, '.tlauncher', 'legacy', 'Minecraft', 'game', 'versions'),
        os.path.join(appdata, '.tlauncher', 'minecraft', 'versions'),
        os.path.join(appdata, '.minecraft', 'versions'),
    ]

    found_jars = []

    for versions_dir in versions_paths:
        if not os.path.isdir(versions_dir):
            continue

        try:
            for item in os.listdir(versions_dir):
                item_path = os.path.join(versions_dir, item)

                if os.path.isdir(item_path):
                    for file in os.listdir(item_path):
                        if (
                            file.lower().endswith('.jar')
                            and 'labymod' in file.lower()
                        ):
                            jar_path = os.path.join(item_path, file)
                            found_jars.append(jar_path)

        except OSError as e:
            print(f"⚠️ Нет доступа к папке {versions_dir}: {e}")
            continue

    return found_jars


def check_labymod_jars(jars):
    """Проверяет список LabyMod клиентов и печатает результаты"""

    if not jars:
        print("❌ LabyMod клиенты не найдены")
        return

    print(f"Найдено LabyMod клиентов: {len(jars)}\n")

    for jar_path in jars:
        jar_name = os.path.basename(jar_path)
        folder_name = os.path.basename(os.path.dirname(jar_path))

        print(f"📁 {folder_name}/{jar_name}")

        _, result = check_jar_file(jar_path)
        print(result)

        print("-" * 50)


def run_labymod_checker():
    """Проверка LabyMod клиентов только по датам компиляции"""

    print("🔍 Проверка LabyMod клиентов")
    print("=" * 50)

    jars = find_labymod_jars()

    if not jars:
        print("❌ LabyMod не найден автоматически")

        custom_path = input(
            "Введите путь к JAR файлу "
            "(или Enter для выхода): "
        ).strip().strip('"').strip("'")

        if custom_path and os.path.isfile(custom_path):
            jars = [custom_path]

        elif custom_path:
            print(f"❌ Файл не существует или это не файл: {custom_path}")

            input("Нажмите Enter для возврата в главное меню...")
            return

        else:
            return

    check_labymod_jars(jars)

    input(
        "\nНажмите Enter для возврата "
        "в главное меню..."
    )


def run_check():
    """Основная функция проверки хешей (пункт меню 1)"""
    checker = MinecraftHashChecker()

    print("=== Проверка хешей Minecraft ===")
    print("Ищу установки Minecraft...")

    # Поиск установок
    found_paths = checker.find_minecraft_installations()

    # Если не нашли — запрашиваем путь
    if not found_paths:
        print("❌ Minecraft не найден в стандартных местах.")

        manual_path = input("Укажите путь к папке Minecraft: ").strip().strip('"').strip("'")

        if manual_path and os.path.isdir(manual_path):
            found_paths.append(manual_path)

        elif manual_path and os.path.exists(manual_path):
            print("❌ Указанный путь не является папкой.")
            input("Нажмите Enter для возврата...")
            return

        else:
            print("❌ Указанный путь не существует.")
            input("Нажмите Enter для возврата...")
            return

    # Меню выбора установки
    print("\n📁 НАЙДЕННЫЕ УСТАНОВКИ:")

    for i, path in enumerate(found_paths, 1):
        print(f"  [{i}] {path}")

    print("  [A] Проверить все")
    print()

    choice = input("Выберите номер установки (или A для всех): ").strip().upper()

    selected_paths = []

    if choice == "A":
        selected_paths = found_paths

    else:
        try:
            index = int(choice) - 1

            if 0 <= index < len(found_paths):
                selected_paths.append(found_paths[index])

            else:
                print("❌ Неверный выбор.")
                input("Нажмите Enter для возврата...")
                return

        except ValueError:
            print("❌ Неверный выбор.")
            input("Нажмите Enter для возврата...")
            return

    # Основная проверка
    totals = new_totals()

    for installation in selected_paths:
        jar_files = checker.check_installation(installation)

        if not jar_files:
            print("  ⚠️ В этой установке нет файлов для проверки")
            continue

        print(f"\n🔍 Проверяю: {installation}")
        print(f"  📊 Найдено JAR файлов: {len(jar_files)}")

        add_totals(totals, scan_jar_collection(checker, jar_files))

    print_jar_summary(totals, "Проверено установок", len(selected_paths))

    input("\nНажмите Enter для возврата в главное меню...")


def run_test_mode():
    """
    Скрытый режим тестирования (код 59).

    Проверяет папку, указанную вручную: JAR файлы в самой папке
    и в подпапках первого уровня. Для обычных версий используется
    конвейер режима 1, затем проверяются LabyMod клиенты,
    найденные в этой же папке.
    """
    checker = MinecraftHashChecker()

    print("=== Режим тестирования ===")
    print("Укажите папку версий: внутри — подпапки с JAR файлами.")
    print("JAR файлы, лежащие прямо в указанной папке, тоже проверяются.")
    print("Пустой ввод — возврат в меню.")

    target = input("Путь к папке: ").strip().strip('"').strip("'")

    if not target:
        return

    target_path = os.path.abspath(target)

    # Проверка пути
    if not os.path.exists(target_path):
        print(f"❌ Путь не существует: {target_path}")
        input("\nНажмите Enter для возврата в главное меню...")
        return

    if not os.path.isdir(target_path):
        print(f"❌ Это не папка: {target_path}")
        input("\nНажмите Enter для возврата в главное меню...")
        return

    # Сбор JAR: сама папка + подпапки первого уровня
    try:
        entries = sorted(os.listdir(target_path))
    except OSError as e:
        print(f"❌ Нет доступа к папке: {e}")
        input("\nНажмите Enter для возврата в главное меню...")
        return

    jar_files = []

    for entry in entries:
        item_path = os.path.join(target_path, entry)

        if os.path.isfile(item_path) and entry.lower().endswith('.jar'):
            jar_files.append(item_path)

        elif os.path.isdir(item_path):
            try:
                for file in sorted(os.listdir(item_path)):
                    file_path = os.path.join(item_path, file)

                    if os.path.isfile(file_path) and file.lower().endswith('.jar'):
                        jar_files.append(file_path)

            except OSError as e:
                print(f"  ⚠️ Нет доступа к папке {entry}: {e}")

    if not jar_files:
        print(f"❌ JAR файлы не найдены: {target_path}")
        input("\nНажмите Enter для возврата в главное меню...")
        return

    print(f"\n🔍 Проверяю: {target_path}")
    print(f"  📊 Найдено JAR файлов: {len(jar_files)}")

    totals = scan_jar_collection(checker, jar_files)

    print_jar_summary(totals, "Проверено папок", 1)

    # LabyMod клиенты из той же папки
    laby_jars = [
        p for p in jar_files
        if 'labymod' in os.path.basename(p).lower()
    ]

    print("\n🔍 Проверка LabyMod клиентов")
    print("=" * 50)

    check_labymod_jars(laby_jars)

    input("\nНажмите Enter для возврата в главное меню...")


def main():
    """Главная функция"""

    while True:
        clear_screen()

        choice = main_menu()

        if choice == '1':
            clear_screen()
            run_check()

        elif choice == '2':
            clear_screen()
            run_labymod_checker()

        elif choice == '59':
            # Скрытый режим тестирования (в меню не отображается)
            clear_screen()
            run_test_mode()

        elif choice == '3':
            print("Выход из программы...")
            break

        else:
            print("Неверный выбор. Попробуйте снова.")
            time.sleep(1)


if __name__ == "__main__":
    main()
