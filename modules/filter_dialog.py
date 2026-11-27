"""
Диалог для настройки и управления фильтрами работ.

Позволяет создавать условия фильтрации по различным полям,
включая специальные фильтры для предшественников и последователей.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QLineEdit, QListWidget, QListWidgetItem,
    QDateEdit, QGroupBox, QRadioButton, QButtonGroup,
    QSpinBox, QDoubleSpinBox, QMessageBox, QCheckBox
)
from PySide6.QtCore import Qt, QDate
from typing import Optional, List, Dict, Any
import pandas as pd

from modules.filters import (
    FilterSet, FilterCondition, Operator, FieldType,
    TASK_FIELDS_REGISTRY, UDF_FIELDS_REGISTRY, load_udf_fields,
    get_field_info, get_operators_for_field_type
)


class FilterDialog(QDialog):
    """
    Диалог для создания и управления фильтрами работ.
    
    Attributes:
        filter_set: набор условий фильтрации
        file_processor: процессор XER-файлов для доступа к данным
    """
    
    def __init__(self, parent, file_processor, current_filter_set: Optional[FilterSet] = None):
        super().__init__(parent)
        self.file_processor = file_processor
        self.filter_set = current_filter_set if current_filter_set else FilterSet()
        
        self.setWindowTitle("Фильтры работ")
        self.setMinimumSize(800, 600)
        
        self.setup_ui()
        self.load_existing_filters()
    
    def setup_ui(self):
        """Создает интерфейс диалога."""
        layout = QVBoxLayout(self)
        
        # Специальные фильтры
        special_group = QGroupBox("Специальные фильтры")
        special_layout = QVBoxLayout(special_group)
        
        # Фильтр по сетевой логике
        network_layout = QHBoxLayout()
        network_layout.addWidget(QLabel("Сетевой фильтр:"))
        
        self.network_code_input = QLineEdit()
        self.network_code_input.setPlaceholderText("Введите идентификатор работы")
        network_layout.addWidget(self.network_code_input, 1)
        
        self.network_direction = QComboBox()
        self.network_direction.addItems(["Предшественники", "Последователи", "Все связанные"])
        network_layout.addWidget(self.network_direction)
        
        self.add_network_btn = QPushButton("Добавить")
        self.add_network_btn.clicked.connect(self.add_network_filter)
        network_layout.addWidget(self.add_network_btn)
        
        special_layout.addLayout(network_layout)
        layout.addWidget(special_group)
        
        # Стандартные фильтры
        standard_group = QGroupBox("Стандартные фильтры")
        standard_layout = QVBoxLayout(standard_group)
        
        # Выбор поля
        field_layout = QHBoxLayout()
        field_layout.addWidget(QLabel("Поле:"))
        
        self.field_combo = QComboBox()
        self._populate_fields()
        self.field_combo.currentTextChanged.connect(self.on_field_changed)
        field_layout.addWidget(self.field_combo, 1)
        standard_layout.addLayout(field_layout)
        
        # Выбор оператора
        operator_layout = QHBoxLayout()
        operator_layout.addWidget(QLabel("Условие:"))
        
        self.operator_combo = QComboBox()
        self.operator_combo.currentIndexChanged.connect(self.update_value_widgets)
        operator_layout.addWidget(self.operator_combo, 1)
        standard_layout.addLayout(operator_layout)
        
        # Значение
        value_layout = QHBoxLayout()
        value_layout.addWidget(QLabel("Значение:"))
        
        self.value_input = QLineEdit()
        self.value_date = QDateEdit()
        self.value_date.setCalendarPopup(True)
        self.value_date.setDisplayFormat("dd.MM.yyyy")
        self.value_date.setDate(QDate.currentDate())
        self.value_number = QDoubleSpinBox()
        self.value_number.setRange(-999999999, 999999999)
        self.value_number.setDecimals(2)
        
        # Для диапазонов
        self.value_input2 = QLineEdit()
        self.value_date2 = QDateEdit()
        self.value_date2.setCalendarPopup(True)
        self.value_date2.setDisplayFormat("dd.MM.yyyy")
        self.value_date2.setDate(QDate.currentDate())
        self.value_number2 = QDoubleSpinBox()
        self.value_number2.setRange(-999999999, 999999999)
        self.value_number2.setDecimals(2)
        
        self.range_separator = QLabel(" - ")
        
        value_layout.addWidget(self.value_input, 1)
        value_layout.addWidget(self.value_date)
        value_layout.addWidget(self.value_number)
        value_layout.addWidget(self.range_separator)
        value_layout.addWidget(self.value_input2, 1)
        value_layout.addWidget(self.value_date2)
        value_layout.addWidget(self.value_number2)
        
        # Скрываем все виджеты значений по умолчанию
        self.value_date.hide()
        self.value_number.hide()
        self.value_input2.hide()
        self.value_date2.hide()
        self.value_number2.hide()
        self.range_separator.hide()
        
        standard_layout.addLayout(value_layout)
        
        # Кнопка добавления фильтра
        add_btn = QPushButton("Добавить условие")
        add_btn.clicked.connect(self.add_condition)
        standard_layout.addWidget(add_btn)
        
        layout.addWidget(standard_group)
        
        # Список активных фильтров
        filters_group = QGroupBox("Активные фильтры")
        filters_layout = QVBoxLayout(filters_group)
        
        # Логика объединения
        logic_layout = QHBoxLayout()
        logic_layout.addWidget(QLabel("Логика объединения:"))
        
        self.logic_and = QRadioButton("И (AND)")
        self.logic_or = QRadioButton("ИЛИ (OR)")
        self.logic_and.setChecked(True)
        
        logic_group = QButtonGroup(self)
        logic_group.addButton(self.logic_and)
        logic_group.addButton(self.logic_or)
        
        logic_layout.addWidget(self.logic_and)
        logic_layout.addWidget(self.logic_or)
        logic_layout.addStretch()
        filters_layout.addLayout(logic_layout)
        
        self.filters_list = QListWidget()
        filters_layout.addWidget(self.filters_list)
        
        # Кнопки управления списком
        list_buttons = QHBoxLayout()
        
        remove_btn = QPushButton("Удалить выбранное")
        remove_btn.clicked.connect(self.remove_selected_filter)
        list_buttons.addWidget(remove_btn)
        
        clear_btn = QPushButton("Очистить все")
        clear_btn.clicked.connect(self.clear_all_filters)
        list_buttons.addWidget(clear_btn)
        
        filters_layout.addLayout(list_buttons)
        layout.addWidget(filters_group)
        
        # Кнопки диалога
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        self.apply_btn = QPushButton("Применить")
        self.apply_btn.clicked.connect(self.accept)
        buttons_layout.addWidget(self.apply_btn)
        
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        buttons_layout.addWidget(cancel_btn)
        
        layout.addLayout(buttons_layout)
        
        # Инициализация
        self.on_field_changed(self.field_combo.currentText())
    
    def _populate_fields(self):
        """Заполняет список доступных полей."""
        # Стандартные поля
        for field_name, field_info in TASK_FIELDS_REGISTRY.items():
            label = field_info.get('label', field_name)
            self.field_combo.addItem(f"{label} ({field_name})", field_name)
        
        # Пользовательские поля (UDF) операций: тип определяется по UDFTYPE
        try:
            load_udf_fields(self.file_processor)
            for udf_name, info in UDF_FIELDS_REGISTRY.items():
                self.field_combo.addItem(info['label'], udf_name)
        except Exception as e:
            print(f"Ошибка загрузки UDF полей: {e}")
    
    def on_field_changed(self, field_text: str):
        """Обработчик изменения выбранного поля."""
        field_name = self.field_combo.currentData()
        if not field_name:
            return
        
        field_info = get_field_info(field_name)
        field_type = field_info.get('type', FieldType.TEXT)
        
        # Обновляем список операторов
        self.operator_combo.clear()
        operators = get_operators_for_field_type(field_type)
        for op in operators:
            self.operator_combo.addItem(op.value, op)
        
        # Обновляем виджеты значений
        self.update_value_widgets()
    
    def update_value_widgets(self):
        """Обновляет видимость виджетов значений в зависимости от типа поля и оператора."""
        field_name = self.field_combo.currentData()
        if not field_name:
            return
        
        field_info = get_field_info(field_name)
        field_type = field_info.get('type', FieldType.TEXT)
        
        operator = self.operator_combo.currentData()
        
        # Скрываем все
        self.value_input.hide()
        self.value_date.hide()
        self.value_number.hide()
        self.value_input2.hide()
        self.value_date2.hide()
        self.value_number2.hide()
        self.range_separator.hide()
        
        # Проверяем, нужно ли значение
        no_value_operators = [
            Operator.IS_EMPTY, Operator.IS_NOT_EMPTY,
            Operator.DATE_IS_EMPTY, Operator.DATE_IS_NOT_EMPTY
        ]
        
        if operator in no_value_operators:
            return
        
        # Показываем нужные виджеты
        if field_type == FieldType.DATE:
            self.value_date.show()
            if operator == Operator.DATE_BETWEEN:
                self.range_separator.show()
                self.value_date2.show()
        elif field_type == FieldType.NUMBER:
            self.value_number.show()
            if operator == Operator.BETWEEN:
                self.range_separator.show()
                self.value_number2.show()
        else:
            self.value_input.show()
    
    def add_condition(self):
        """Добавляет новое условие фильтрации."""
        field_name = self.field_combo.currentData()
        if not field_name:
            return
        
        field_info = get_field_info(field_name)
        field_type = field_info.get('type', FieldType.TEXT)
        operator = self.operator_combo.currentData()
        
        # Получаем значение
        value = None
        no_value_operators = [
            Operator.IS_EMPTY, Operator.IS_NOT_EMPTY,
            Operator.DATE_IS_EMPTY, Operator.DATE_IS_NOT_EMPTY
        ]
        
        if operator not in no_value_operators:
            if field_type == FieldType.DATE:
                if operator == Operator.DATE_BETWEEN:
                    value = [
                        self.value_date.date().toString("yyyy-MM-dd"),
                        self.value_date2.date().toString("yyyy-MM-dd")
                    ]
                else:
                    value = self.value_date.date().toString("yyyy-MM-dd")
            elif field_type == FieldType.NUMBER:
                if operator == Operator.BETWEEN:
                    value = [self.value_number.value(), self.value_number2.value()]
                else:
                    value = self.value_number.value()
            else:
                value = self.value_input.text()
                if not value:
                    QMessageBox.warning(self, "Внимание", "Введите значение для фильтра")
                    return
        
        # Создаем условие
        condition = FilterCondition(field_name, operator, value, field_type)
        self.filter_set.add_condition(condition)
        
        # Добавляем в список
        label = field_info.get('label', field_name)
        if isinstance(value, list):
            value_str = f"{value[0]} - {value[1]}"
        else:
            value_str = str(value) if value is not None else ""
        
        item_text = f"{label}: {operator.value} {value_str}"
        item = QListWidgetItem(item_text)
        item.setData(Qt.ItemDataRole.UserRole, len(self.filter_set.conditions) - 1)
        self.filters_list.addItem(item)
    
    def add_network_filter(self):
        """Добавляет фильтр по сетевой логике (предшественники/последователи)."""
        task_code = self.network_code_input.text().strip()
        if not task_code:
            QMessageBox.warning(self, "Внимание", "Введите идентификатор работы")
            return
        
        direction_text = self.network_direction.currentText()
        if direction_text == "Предшественники":
            direction = "predecessors"
        elif direction_text == "Последователи":
            direction = "successors"
        else:
            direction = "both"
        
        try:
            # Получаем task_ids через сетевую логику
            task_ids = self._get_network_task_ids(task_code, direction)
            
            if not task_ids:
                QMessageBox.information(self, "Информация", 
                    f"Не найдено связанных работ для '{task_code}'")
                return
            
            # Создаем условие фильтрации по списку task_id (int)
            condition = FilterCondition(
                'task_id',
                Operator.IN_LIST,
                [str(tid) for tid in task_ids],  # Преобразуем в строки для сравнения
                FieldType.TEXT
            )
            self.filter_set.add_condition(condition)
            
            # Добавляем в список
            item_text = f"Сеть: {task_code} → {direction_text} ({len(task_ids)} работ)"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, len(self.filter_set.conditions) - 1)
            self.filters_list.addItem(item)
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при создании сетевого фильтра: {str(e)}")
    
    def _get_network_task_ids(self, task_code: str, direction: str) -> set:
        """
        Получает множество task_id связанных работ через сетевую логику.
        
        Args:
            task_code: идентификатор работы
            direction: направление ('predecessors', 'successors', 'both')
        
        Returns:
            Множество task_id (int)
        """
        # Используем метод get_network_task_ids из file_processor
        direction_map = {
            'predecessors': 'pred',
            'successors': 'succ',
            'both': 'both'
        }
        
        xer_direction = direction_map.get(direction, 'pred')
        
        try:
            task_ids = self.file_processor.get_network_task_ids(
                task_code, 
                xer_direction, 
                include_self=True
            )
            return task_ids
        except ValueError as e:
            # Работа не найдена
            raise e
        except Exception as e:
            print(f"Ошибка при получении связанных работ: {e}")
            return set()
    
    def remove_selected_filter(self):
        """Удаляет выбранное условие из списка."""
        current_item = self.filters_list.currentItem()
        if not current_item:
            return
        
        index = current_item.data(Qt.ItemDataRole.UserRole)
        
        # Удаляем из filter_set
        if 0 <= index < len(self.filter_set.conditions):
            self.filter_set.conditions.pop(index)
        
        # Удаляем из списка
        self.filters_list.takeItem(self.filters_list.row(current_item))
        
        # Обновляем индексы в оставшихся элементах
        for i in range(self.filters_list.count()):
            item = self.filters_list.item(i)
            old_index = item.data(Qt.ItemDataRole.UserRole)
            if old_index > index:
                item.setData(Qt.ItemDataRole.UserRole, old_index - 1)
    
    def clear_all_filters(self):
        """Очищает все фильтры."""
        self.filter_set.clear()
        self.filters_list.clear()
    
    def load_existing_filters(self):
        """Загружает существующие фильтры в список."""
        for i, condition in enumerate(self.filter_set.conditions):
            field_info = get_field_info(condition.field)
            label = field_info.get('label', condition.field)
            
            value_str = ""
            if condition.value is not None:
                if isinstance(condition.value, list):
                    value_str = f"{condition.value[0]} - {condition.value[1]}"
                else:
                    value_str = str(condition.value)
            
            item_text = f"{label}: {condition.operator.value} {value_str}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, i)
            self.filters_list.addItem(item)
        
        # Устанавливаем логику
        if self.filter_set.logic == 'OR':
            self.logic_or.setChecked(True)
        else:
            self.logic_and.setChecked(True)
    
    def accept(self):
        """Применяет фильтры и закрывает диалог."""
        # Обновляем логику
        self.filter_set.logic = 'OR' if self.logic_or.isChecked() else 'AND'
        super().accept()
    
    def get_filter_set(self) -> FilterSet:
        """Возвращает настроенный набор фильтров."""
        return self.filter_set
