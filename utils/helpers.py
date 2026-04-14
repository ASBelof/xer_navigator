"""
Вспомогательные утилиты для приложения XER File Analyzer.

Этот модуль содержит общие функции для форматирования, валидации
и других вспомогательных операций.
"""

import os
from typing import List, Tuple

def format_file_size(size_bytes: int) -> str:
    """
    Форматирует размер файла в читаемый вид.
    
    Args:
        size_bytes (int): Размер файла в байтах
        
    Returns:
        str: Отформатированный размер (например, "1.5 MB")
    
    Examples:
        >>> format_file_size(1024)
        '1.0 KB'
        >>> format_file_size(1500000)
        '1.4 MB'
    """
    if size_bytes == 0:
        return "0 B"
    
    units = ['B', 'KB', 'MB', 'GB', 'TB']
    unit_index = 0
    size = float(size_bytes)
    
    while size >= 1024.0 and unit_index < len(units) - 1:
        size /= 1024.0
        unit_index += 1
    
    # Форматируем с одним знаком после запятой, но убираем .0 если число целое
    if size.is_integer():
        return f"{int(size)} {units[unit_index]}"
    else:
        return f"{size:.1f} {units[unit_index]}"

def format_number(number: int) -> str:
    """
    Форматирует числа с разделителями тысяч.
    
    Args:
        number (int): Число для форматирования
        
    Returns:
        str: Число с разделителями тысяч
    
    Examples:
        >>> format_number(1000000)
        '1,000,000'
        >>> format_number(12345)
        '12,345'
    """
    return f"{number:,}"

def get_russian_plural(number: int, word_forms: List[str]) -> str:
    """
    Возвращает правильную форму слова для русского языка.
    
    Args:
        number (int): Число для которого определяется форма
        word_forms (List[str]): Список из трех форм слова:
            [форма_1, форма_2, форма_множественная]
            
    Returns:
        str: Правильная форма слова
    
    Examples:
        >>> get_russian_plural(1, ['строка', 'строки', 'строк'])
        'строка'
        >>> get_russian_plural(2, ['строка', 'строки', 'строк'])
        'строки'
        >>> get_russian_plural(5, ['строка', 'строки', 'строк'])
        'строк'
    """
    if not word_forms or len(word_forms) != 3:
        raise ValueError("word_forms должен содержать 3 формы слова")
    
    if number % 10 == 1 and number % 100 != 11:
        return word_forms[0]
    elif number % 10 in [2, 3, 4] and number % 100 not in [12, 13, 14]:
        return word_forms[1]
    else:
        return word_forms[2]

def format_rows_count(rows: int) -> str:
    """
    Форматирует количество строк с правильным склонением.
    
    Args:
        rows (int): Количество строк
        
    Returns:
        str: Отформатированная строка с правильным склонением
    
    Examples:
        >>> format_rows_count(1)
        '1 строка'
        >>> format_rows_count(2)
        '2 строки'
        >>> format_rows_count(5)
        '5 строк'
    """
    word_forms = ['строка', 'строки', 'строк']
    plural_form = get_russian_plural(rows, word_forms)
    return f"{format_number(rows)} {plural_form}"

def get_file_extension(file_path: str) -> str:
    """
    Возвращает расширение файла в нижнем регистре.
    
    Args:
        file_path (str): Путь к файлу
        
    Returns:
        str: Расширение файла (например, ".xer")
    
    Examples:
        >>> get_file_extension("file.xer")
        '.xer'
        >>> get_file_extension("/path/to/file.XER")
        '.xer'
    """
    return os.path.splitext(file_path)[1].lower()

def validate_xer_file(file_path: str) -> bool:
    """
    Проверяет, является ли файл корректным XER-файлом.
    
    Args:
        file_path (str): Путь к проверяемому файлу
        
    Returns:
        bool: True если файл является XER-файлом, иначе False
    
    Examples:
        >>> validate_xer_file("project.xer")
        True
        >>> validate_xer_file("document.txt")
        False
    """
    if not os.path.exists(file_path):
        return False
    
    # Проверяем расширение
    if get_file_extension(file_path) != '.xer':
        return False
    
    # Проверяем, что файл не пустой
    file_size = os.path.getsize(file_path)
    if file_size == 0:
        return False
    
    # Проверяем содержимое (должны быть признаки XER формата)
    try:
        with open(file_path, 'r', encoding='cp1251', errors='ignore') as f:
            # Читаем первые 2000 символов для проверки
            content = f.read(2000)
            
            # XER файлы должны содержать маркеры таблиц и записей
            has_table_marker = '%T' in content
            has_record_marker = '%R' in content
            has_field_marker = '%F' in content
            
            return has_table_marker and has_record_marker and has_field_marker
            
    except (IOError, UnicodeDecodeError, Exception):
        return False

def safe_int_conversion(value: str, default: int = 0) -> int:
    """
    Безопасно преобразует строку в целое число.
    
    Args:
        value (str): Строка для преобразования
        default (int): Значение по умолчанию при ошибке
        
    Returns:
        int: Преобразованное число или значение по умолчанию
    
    Examples:
        >>> safe_int_conversion("123")
        123
        >>> safe_int_conversion("abc", 0)
        0
    """
    try:
        return int(value)
    except (ValueError, TypeError):
        return default

def truncate_text(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """
    Обрезает текст до указанной длины и добавляет суффикс если нужно.
    
    Args:
        text (str): Исходный текст
        max_length (int): Максимальная длина
        suffix (str): Суффикс для обрезанного текста
        
    Returns:
        str: Обрезанный текст
    
    Examples:
        >>> truncate_text("Очень длинный текст который нужно обрезать", 20)
        'Очень длинный текст...'
    """
    if len(text) <= max_length:
        return text
    else:
        return text[:max_length - len(suffix)] + suffix

# Дополнительные функции для будущего использования
def is_valid_filename(filename: str) -> bool:
    """
    Проверяет, является ли имя файла допустимым.
    
    Args:
        filename (str): Имя файла для проверки
        
    Returns:
        bool: True если имя файла допустимо
    """
    if not filename or filename.strip() == "":
        return False
    
    # Запрещенные символы в именах файлов Windows
    invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    
    return not any(char in filename for char in invalid_chars)

def get_filename_without_extension(file_path: str) -> str:
    """
    Возвращает имя файла без расширения.
    
    Args:
        file_path (str): Путь к файлу
        
    Returns:
        str: Имя файла без расширения
    """
    return os.path.splitext(os.path.basename(file_path))[0]

def parse_xer_date(date_str: str) -> str:
    """
    Парсит дату из XER-формата в читаемый вид.
    
    Args:
        date_str (str): Дата в формате XER
        
    Returns:
        str: Отформатированная дата или исходная строка
    """
    if not date_str:
        return ""
    
    try:
        # Убираем временную часть если есть
        if ' ' in date_str:
            date_part = date_str.split(' ')[0]
            # Пытаемся разобрать дату в формате YYYY-MM-DD
            parts = date_part.split('-')
            if len(parts) == 3:
                year, month, day = parts
                return f"{day}.{month}.{year}"
        
        return date_str
    except:
        return date_str

def format_duration(hours: str) -> str:
    """
    Форматирует длительность из часов в дни.
    
    Args:
        hours (str): Количество часов
        
    Returns:
        str: Отформатированная длительность в днях
    """
    try:
        hours_float = float(hours)
        if hours_float == 0:
            return "0d"
        
        days = hours_float / 8.0  # Предполагаем 8-часовой рабочий день
        if days.is_integer():
            return f"{int(days)}d"
        else:
            return f"{days:.1f}d"
    except (ValueError, TypeError):
        return "0d"

def get_task_status_name(status_code: str) -> str:
    """
    Возвращает читаемое название статуса работы.
    
    Args:
        status_code (str): Код статуса из XER
        
    Returns:
        str: Читаемое название статуса
    """
    status_mapping = {
        'TK_Active': 'Активна',
        'TK_Complete': 'Завершена', 
        'TK_NotStart': 'Не начата',
        'TK_Planned': 'Планируется',
        'TK_WhatIf': 'Что-если',
        '': 'Не определена'
    }
    return status_mapping.get(status_code, status_code)

def get_link_type_name(link_type: str) -> str:
    """
    Возвращает читаемое название типа связи.
    
    Args:
        link_type (str): Тип связи из XER
        
    Returns:
        str: Читаемое название типа связи
    """
    type_mapping = {
        'PR_FS': 'ФС',
        'FS': 'ФС',
        'PR_FF': 'ФФ',
        'FF': 'ФФ',
        'PR_SS': 'СС',
        'SS': 'СС',
        'PR_SF': 'СФ',
        'SF': 'СФ',
        '': ''
    }
    return type_mapping.get(link_type, link_type)


if __name__ == "__main__":
    # Тестирование функций
    print("Тестирование helpers:")
    print(f"format_file_size(1024) = {format_file_size(1024)}")
    print(f"format_number(1234567) = {format_number(1234567)}")
    print(f"format_rows_count(1) = {format_rows_count(1)}")
    print(f"format_rows_count(2) = {format_rows_count(2)}")
    print(f"format_rows_count(5) = {format_rows_count(5)}")
    print(f"get_file_extension('test.xer') = {get_file_extension('test.xer')}")
    

