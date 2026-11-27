"""
Модуль для фильтрации работ в XER-файлах.

Содержит классы и функции для создания условий фильтрации,
применения фильтров к данным и управления наборами фильтров.
"""

import pandas as pd
import re
from typing import Set, List, Optional, Any, Dict
from enum import Enum


class FieldType(Enum):
    """Типы полей для фильтрации."""
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    ENUM = "enum"
    BOOLEAN = "boolean"


class Operator(Enum):
    """Операторы сравнения для фильтров."""
    # Текстовые
    CONTAINS = "содержит"
    NOT_CONTAINS = "не содержит"
    EQUALS = "равно"
    NOT_EQUALS = "не равно"
    STARTS_WITH = "начинается с"
    ENDS_WITH = "заканчивается на"
    REGEX = "regex"
    IN_LIST = "в списке"
    IS_EMPTY = "пусто"
    IS_NOT_EMPTY = "не пусто"
    
    # Числовые
    GREATER = "больше"
    GREATER_EQUAL = "больше или равно"
    LESS = "меньше"
    LESS_EQUAL = "меньше или равно"
    BETWEEN = "между"
    
    # Даты
    BEFORE = "до"
    AFTER = "после"
    DATE_BETWEEN = "в диапазоне"
    DATE_IS_EMPTY = "дата не указана"
    DATE_IS_NOT_EMPTY = "дата указана"


class FilterCondition:
    """
    Условие фильтрации.
    
    Attributes:
        field: имя поля для фильтрации
        operator: оператор сравнения
        value: значение для сравнения
        field_type: тип поля
    """
    
    def __init__(self, field: str, operator: Operator, value: Any = None, field_type: FieldType = FieldType.TEXT):
        self.field = field
        self.operator = operator
        self.value = value
        self.field_type = field_type
    
    def apply(self, df: pd.DataFrame) -> pd.Series:
        """
        Применяет условие к DataFrame и возвращает булеву маску.
        
        Args:
            df: DataFrame с данными для фильтрации
            
        Returns:
            Булева Series с результатами фильтрации
        """
        if self.field not in df.columns:
            return pd.Series([False] * len(df), index=df.index)
        
        series = df[self.field]
        
        # Обработка пустых значений
        if self.operator == Operator.IS_EMPTY or self.operator == Operator.DATE_IS_EMPTY:
            return series.isna() | (series.astype(str).str.strip() == '')
        
        if self.operator == Operator.IS_NOT_EMPTY or self.operator == Operator.DATE_IS_NOT_EMPTY:
            return series.notna() & (series.astype(str).str.strip() != '')
        
        # Текстовые операторы
        if self.field_type == FieldType.TEXT:
            series_str = series.astype(str).str.lower()
            value_str = str(self.value).lower() if self.value else ""
            
            if self.operator == Operator.CONTAINS:
                return series_str.str.contains(value_str, na=False, regex=False)
            elif self.operator == Operator.NOT_CONTAINS:
                return ~series_str.str.contains(value_str, na=False, regex=False)
            elif self.operator == Operator.EQUALS:
                return series_str == value_str
            elif self.operator == Operator.NOT_EQUALS:
                return series_str != value_str
            elif self.operator == Operator.STARTS_WITH:
                return series_str.str.startswith(value_str, na=False)
            elif self.operator == Operator.ENDS_WITH:
                return series_str.str.endswith(value_str, na=False)
            elif self.operator == Operator.REGEX:
                try:
                    return series_str.str.contains(value_str, na=False, regex=True)
                except:
                    return pd.Series([False] * len(df), index=df.index)
            elif self.operator == Operator.IN_LIST:
                if isinstance(self.value, str):
                    values = [v.strip().lower() for v in self.value.split(',')]
                else:
                    values = [str(v).lower() for v in self.value]
                return series_str.isin(values)
        
        # Числовые операторы
        elif self.field_type == FieldType.NUMBER:
            series_num = pd.to_numeric(series, errors='coerce')
            
            if self.operator == Operator.EQUALS:
                return series_num == float(self.value)
            elif self.operator == Operator.NOT_EQUALS:
                return series_num != float(self.value)
            elif self.operator == Operator.GREATER:
                return series_num > float(self.value)
            elif self.operator == Operator.GREATER_EQUAL:
                return series_num >= float(self.value)
            elif self.operator == Operator.LESS:
                return series_num < float(self.value)
            elif self.operator == Operator.LESS_EQUAL:
                return series_num <= float(self.value)
            elif self.operator == Operator.BETWEEN:
                if isinstance(self.value, (list, tuple)) and len(self.value) == 2:
                    return (series_num >= float(self.value[0])) & (series_num <= float(self.value[1]))
        
        # Операторы дат
        elif self.field_type == FieldType.DATE:
            series_date = pd.to_datetime(series, errors='coerce')
            
            if self.operator == Operator.BEFORE:
                value_date = pd.to_datetime(self.value, errors='coerce')
                return series_date < value_date
            elif self.operator == Operator.AFTER:
                value_date = pd.to_datetime(self.value, errors='coerce')
                return series_date > value_date
            elif self.operator == Operator.DATE_BETWEEN:
                if isinstance(self.value, (list, tuple)) and len(self.value) == 2:
                    date1 = pd.to_datetime(self.value[0], errors='coerce')
                    date2 = pd.to_datetime(self.value[1], errors='coerce')
                    return (series_date >= date1) & (series_date <= date2)
        
        # Перечисления
        elif self.field_type == FieldType.ENUM:
            if self.operator in (Operator.IN_LIST, Operator.EQUALS, Operator.NOT_EQUALS):
                if isinstance(self.value, str):
                    values = [v.strip() for v in self.value.split(',')]
                else:
                    values = [str(v) for v in self.value] if isinstance(self.value, list) else [str(self.value)]
                mask = series.astype(str).isin(values)
                return ~mask if self.operator == Operator.NOT_EQUALS else mask
        
        return pd.Series([False] * len(df), index=df.index)
    
    def __repr__(self):
        return f"FilterCondition({self.field} {self.operator.value} {self.value})"


class FilterSet:
    """
    Набор условий фильтрации с логикой И/ИЛИ.
    
    Attributes:
        conditions: список условий фильтрации
        logic: логика объединения ('AND' или 'OR')
    """
    
    def __init__(self, logic: str = 'AND'):
        self.conditions: List[FilterCondition] = []
        self.logic = logic.upper()
    
    def add_condition(self, condition: FilterCondition):
        """Добавляет условие в набор."""
        self.conditions.append(condition)
    
    def apply(self, df: pd.DataFrame) -> pd.Series:
        """
        Применяет все условия к DataFrame.
        
        Returns:
            Булева Series с результатами фильтрации
        """
        if not self.conditions:
            return pd.Series([True] * len(df), index=df.index)
        
        masks = [condition.apply(df) for condition in self.conditions]
        
        if self.logic == 'AND':
            result = masks[0]
            for mask in masks[1:]:
                result &= mask
            return result
        else:  # OR
            result = masks[0]
            for mask in masks[1:]:
                result |= mask
            return result
    
    def get_filtered_task_ids(self, df: pd.DataFrame) -> Set[str]:
        """
        Возвращает множество task_id, соответствующих условиям фильтрации.
        
        Args:
            df: DataFrame с данными TASK
            
        Returns:
            Множество task_id
        """
        mask = self.apply(df)
        filtered_df = df[mask]
        return set(filtered_df['task_id'].astype(str).tolist())
    
    def clear(self):
        """Очищает все условия."""
        self.conditions.clear()
    
    def __len__(self):
        return len(self.conditions)
    
    def __repr__(self):
        return f"FilterSet(logic={self.logic}, conditions={len(self.conditions)})"


# Реестр полей с типами и описаниями
TASK_FIELDS_REGISTRY = {
    # Идентификация
    'task_code': {'type': FieldType.TEXT, 'label': 'Идентификатор'},
    'task_name': {'type': FieldType.TEXT, 'label': 'Наименование'},
    'task_id': {'type': FieldType.TEXT, 'label': 'ID операции'},
    
    # Статусы и типы
    'status_code': {'type': FieldType.ENUM, 'label': 'Статус',
                   'values': ['TK_NotStart', 'TK_Active', 'TK_Complete']},
    'task_type': {'type': FieldType.ENUM, 'label': 'Тип операции',
                 'values': ['TT_Mile', 'TT_Task', 'TT_Rsrc', 'TT_LOE', 'TT_FinMile']},
    
    # Даты плановые
    'target_start_date': {'type': FieldType.DATE, 'label': 'План. начало'},
    'target_end_date': {'type': FieldType.DATE, 'label': 'План. окончание'},
    
    # Даты расчетные
    'early_start_date': {'type': FieldType.DATE, 'label': 'Раннее начало'},
    'early_end_date': {'type': FieldType.DATE, 'label': 'Раннее окончание'},
    'late_start_date': {'type': FieldType.DATE, 'label': 'Позднее начало'},
    'late_end_date': {'type': FieldType.DATE, 'label': 'Позднее окончание'},
    
    # Даты фактические
    'act_start_date': {'type': FieldType.DATE, 'label': 'Факт. начало'},
    'act_end_date': {'type': FieldType.DATE, 'label': 'Факт. окончание'},
    'expect_end_date': {'type': FieldType.DATE, 'label': 'Ожидаемое окончание'},
    
    # Длительности
    'target_drtn_hr_cnt': {'type': FieldType.NUMBER, 'label': 'Длительность план. (ч)'},
    'remain_drtn_hr_cnt': {'type': FieldType.NUMBER, 'label': 'Длительность остат. (ч)'},
    'act_this_per_work_qty': {'type': FieldType.NUMBER, 'label': 'Трудозатраты факт.'},
    
    # Резервы
    'total_float_hr_cnt': {'type': FieldType.NUMBER, 'label': 'Полный резерв (ч)'},
    'free_float_hr_cnt': {'type': FieldType.NUMBER, 'label': 'Свободный резерв (ч)'},
    
    # Ограничения
    'cstr_type': {'type': FieldType.ENUM, 'label': 'Тип ограничения',
                 'values': ['CS_MSO', 'CS_MSOA', 'CS_MSOB', 'CS_MEO', 'CS_MEOA', 'CS_MEOB', 'CS_ALAP']},
    'cstr_date': {'type': FieldType.DATE, 'label': 'Дата ограничения'},
    
    # Структура
    'wbs_id': {'type': FieldType.TEXT, 'label': 'WBS ID'},
    'clndr_id': {'type': FieldType.TEXT, 'label': 'ID календаря'},
}


# Реестр пользовательских полей (UDF) текущего файла: 'udf_<id>' -> {'type', 'label'}
UDF_FIELDS_REGISTRY: Dict[str, Dict[str, Any]] = {}

_UDF_TYPE_MAP = {
    'FT_INT': FieldType.NUMBER,
    'FT_DOUBLE': FieldType.NUMBER,
    'FT_FLOAT': FieldType.NUMBER,
    'FT_MONEY': FieldType.NUMBER,
    'FT_START_DATE': FieldType.DATE,
    'FT_END_DATE': FieldType.DATE,
    'FT_TEXT': FieldType.TEXT,
}


def _first_text(*values) -> str:
    """Первое непустое строковое значение (NaN и пустые строки пропускаются)."""
    for v in values:
        if v is not None and not (isinstance(v, float) and pd.isna(v)) and str(v).strip():
            return str(v).strip()
    return ''


def load_udf_fields(file_processor) -> Dict[str, Dict[str, Any]]:
    """
    Заполняет реестр пользовательских полей операций из UDFTYPE (table_name == 'TASK').
    Тип поля определяется по logical_data_type.
    """
    UDF_FIELDS_REGISTRY.clear()
    data3 = getattr(file_processor, 'data3', None) or {}
    if 'UDFTYPE' not in data3:
        return UDF_FIELDS_REGISTRY
    df = data3['UDFTYPE']
    if df.empty:
        return UDF_FIELDS_REGISTRY
    if 'table_name' in df.columns:
        df = df[df['table_name'] == 'TASK']
    for _, row in df.iterrows():
        type_id = str(row.get('udf_type_id'))
        label = _first_text(row.get('udf_type_label'), row.get('udf_type_name'), type_id)
        logical = _first_text(row.get('logical_data_type'))
        UDF_FIELDS_REGISTRY[f'udf_{type_id}'] = {
            'type': _UDF_TYPE_MAP.get(logical, FieldType.TEXT),
            'label': f'UDF: {label}',
        }
    return UDF_FIELDS_REGISTRY


def add_udf_columns(file_processor, task_df: pd.DataFrame, field_names) -> pd.DataFrame:
    """
    Возвращает копию task_df с добавленными колонками 'udf_<id>' для UDF,
    которые используются в фильтре (значения берутся из UDFVALUE).
    """
    needed = [f for f in field_names if f in UDF_FIELDS_REGISTRY]
    if not needed:
        return task_df

    result = task_df.copy()
    data3 = getattr(file_processor, 'data3', None) or {}
    if 'UDFVALUE' not in data3 or data3['UDFVALUE'].empty:
        for f in needed:
            result[f] = ''
        return result

    ids = {f[len('udf_'):] for f in needed}
    uv = data3['UDFVALUE']
    uv = uv[uv['udf_type_id'].astype(str).isin(ids)]

    value = pd.Series('', index=uv.index, dtype=object)
    for col in ('udf_text', 'udf_number', 'udf_date'):
        if col in uv.columns:
            col_values = uv[col].fillna('').astype(str)
            value = value.where(value != '', col_values)

    tmp = pd.DataFrame({
        'task_id': uv['fk_id'].astype(str),
        'udf': 'udf_' + uv['udf_type_id'].astype(str),
        'value': value,
    }).drop_duplicates(['task_id', 'udf'])
    wide = tmp.pivot(index='task_id', columns='udf', values='value') if not tmp.empty else pd.DataFrame()

    keys = result['task_id'].astype(str)
    for f in needed:
        if f in wide.columns:
            result[f] = keys.map(wide[f]).fillna('')
        else:
            result[f] = ''
    return result


def get_field_info(field_name: str) -> Dict[str, Any]:
    """Возвращает информацию о поле из реестров (стандартных и пользовательских)."""
    if field_name in TASK_FIELDS_REGISTRY:
        return TASK_FIELDS_REGISTRY[field_name]
    if field_name in UDF_FIELDS_REGISTRY:
        return UDF_FIELDS_REGISTRY[field_name]
    return {
        'type': FieldType.TEXT,
        'label': field_name
    }


def get_operators_for_field_type(field_type: FieldType) -> List[Operator]:
    """Возвращает список доступных операторов для типа поля."""
    if field_type == FieldType.TEXT:
        return [
            Operator.CONTAINS,
            Operator.NOT_CONTAINS,
            Operator.EQUALS,
            Operator.NOT_EQUALS,
            Operator.STARTS_WITH,
            Operator.ENDS_WITH,
            Operator.IN_LIST,
            Operator.IS_EMPTY,
            Operator.IS_NOT_EMPTY,
        ]
    elif field_type == FieldType.NUMBER:
        return [
            Operator.EQUALS,
            Operator.NOT_EQUALS,
            Operator.GREATER,
            Operator.GREATER_EQUAL,
            Operator.LESS,
            Operator.LESS_EQUAL,
            Operator.BETWEEN,
            Operator.IS_EMPTY,
            Operator.IS_NOT_EMPTY,
        ]
    elif field_type == FieldType.DATE:
        return [
            Operator.BEFORE,
            Operator.AFTER,
            Operator.DATE_BETWEEN,
            Operator.DATE_IS_EMPTY,
            Operator.DATE_IS_NOT_EMPTY,
        ]
    elif field_type == FieldType.ENUM:
        return [
            Operator.IN_LIST,
            Operator.EQUALS,
            Operator.NOT_EQUALS,
        ]
    else:
        return [Operator.EQUALS]
