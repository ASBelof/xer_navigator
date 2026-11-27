"""
Модули приложения XER File Analyzer.

Этот пакет содержит основные компоненты приложения:
- file_parser - работа с XER-файлами
- gui_components - элементы графического интерфейса
- filters - система фильтрации работ
- filter_dialog - диалог настройки фильтров
"""

from .gui_components import TablesTab, WorksTab
from .file_processor import XerFile, open_file
from .filters import FilterSet, FilterCondition, Operator, FieldType
from .filter_dialog import FilterDialog

# Версия модулей
VERSION = "1.0.0"

# Экспортируемые классы для удобного импорта
__all__ = [
    'TablesTab',
    'VERSION',
    'WorksTab',
    'XerFile',
    'open_file',
    'FilterSet',
    'FilterCondition',
    'Operator',
    'FieldType',
    'FilterDialog',
]
