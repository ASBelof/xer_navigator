"""
Модули приложения XER File Analyzer.

Этот пакет содержит основные компоненты приложения:
- file_parser - работа с XER-файлами
- gui_components - элементы графического интерфейса
"""

from .gui_components import TablesTab, WorksTab
from .file_processor import XerFile, open_file

# Версия модулей
VERSION = "1.0.0"

# Экспортируемые классы для удобного импорта
__all__ = [
    'TablesTab',
    'VERSION',
    'WorksTab',
    'XerFile',
    'open_file'
]
