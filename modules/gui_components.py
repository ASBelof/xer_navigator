"""
Модуль графических компонентов приложения XER File Analyzer.

Содержит классы для создания и управления пользовательским интерфейсом:
- TablesTab: Вкладка для работы с таблицами XER-файла
- WorksTab: Вкладка для отображения иерархии работ и их связей

Classes:
    TablesTab: Управляет вкладкой со списком таблиц и чекбоксами выбора
    WorksTab: Управляет вкладкой с деревом работ и связями между ними
"""

import re

import pandas as pd

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTreeWidget, QTreeWidgetItem, QHeaderView, QSplitter,
    QGroupBox, QAbstractItemView, QDialog, QFormLayout, QLineEdit,
    QTableWidget, QTableWidgetItem, QApplication, QProgressDialog,
    QTabWidget, QMenu
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from typing import List, Tuple, Dict, Set, Any
from utils.helpers import format_rows_count


class CheckboxTreeWidgetItem(QTreeWidgetItem):
    """Элемент дерева с чекбоксом для выбора таблиц."""
    
    def __init__(self, parent=None, table_name: str = ""):
        super().__init__(parent, QTreeWidgetItem.UserType)
        self.table_name = table_name
        self.setFlags(self.flags() | Qt.ItemIsUserCheckable)
        self.setCheckState(0, Qt.Checked)


_DATE_RE = re.compile(r'^(\d{2})\.(\d{2})\.(\d{4})$')


def _date_sort_key(text: str):
    """
    Преобразует строку вида ДД.ММ.ГГГГ в кортеж (ГГГГ, ММ, ДД) для сортировки.
    Пустая строка -> (0, 0, 0). Если формат не распознан - возвращает None.
    """
    text = (text or "").strip()
    if not text:
        return (0, 0, 0)
    match = _DATE_RE.match(text)
    if not match:
        return None
    day, month, year = match.groups()
    return (int(year), int(month), int(day))


class SortableTreeWidgetItem(QTreeWidgetItem):
    """
    Элемент дерева, который при сортировке сравнивает даты формата ДД.ММ.ГГГГ
    как даты, а не как строки. Остальные значения сравниваются как обычно.
    """

    def __lt__(self, other):
        tree = self.treeWidget()
        column = tree.sortColumn() if tree is not None else 0

        left_text = self.text(column)
        right_text = other.text(column)

        left_key = _date_sort_key(left_text)
        right_key = _date_sort_key(right_text)
        # Сравниваем как даты, только если оба значения - даты (или пустые)
        # и хотя бы одно из них - реальная дата
        if left_key is not None and right_key is not None and (left_key != (0, 0, 0) or right_key != (0, 0, 0)):
            return left_key < right_key

        return left_text < right_text


class TablesTab:
    """
    Вкладка для отображения и управления таблицами XER-файла.

    Предоставляет интерфейс для:
    - Просмотра списка всех таблиц XER-файла
    - Выбора таблиц для сохранения через чекбоксы
    - Управления массовым выделением таблиц
    - Отображения количества записей в каждой таблице
    """

    def __init__(self, parent_widget):
        """
        Инициализирует вкладку таблиц.

        Args:
            parent_widget (QWidget): Родительский виджет для размещения вкладки
        """
        self.parent_widget = parent_widget
        self.file_processor = None
        self.tree = None
        self.table_preview = None
        self.table_search_input = None
        self.current_table_df = pd.DataFrame()
        self.checkboxes = {}  # Словарь для хранения элементов
        self.selected_tables = set()  # Множество выбранных таблиц
        self.setup_ui()

    def setup_ui(self):
        """
        Создает и настраивает весь пользовательский интерфейс вкладки.
        """
        layout = QVBoxLayout(self.parent_widget)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Главный splitter: левая и правая части
        main_splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(main_splitter)

        # Левая часть (текущий функционал)
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        title_label = QLabel("Таблицы xer-файла")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        left_layout.addWidget(title_label)

        desc_label = QLabel("Выберите таблицы для сохранения в XER-файл")
        desc_label.setStyleSheet("color: gray;")
        left_layout.addWidget(desc_label)

        self.setup_selection_controls(left_layout)
        self.create_tables_treeview(left_layout)

        self.status_label = QLabel("XER-файл не загружен. Выберите 'Файл → Открыть xer-файл'")
        self.status_label.setStyleSheet("color: blue;")
        left_layout.addWidget(self.status_label)

        main_splitter.addWidget(left_widget)

        # Правая часть (содержимое выбранной таблицы)
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_title = QLabel("Содержимое таблицы")
        right_title_font = QFont()
        right_title_font.setPointSize(14)
        right_title_font.setBold(True)
        right_title.setFont(right_title_font)
        right_layout.addWidget(right_title)

        self.table_search_input = QLineEdit()
        self.table_search_input.setPlaceholderText("Поиск по содержимому таблицы...")
        self.table_search_input.textChanged.connect(self.filter_table_data)
        right_layout.addWidget(self.table_search_input)

        self.table_preview = QTableWidget()
        self.table_preview.setSortingEnabled(True)
        self.table_preview.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table_preview.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table_preview.setEditTriggers(QAbstractItemView.NoEditTriggers)
        right_layout.addWidget(self.table_preview)
        self.copy_shortcut = QShortcut(QKeySequence("Ctrl+C"), self.table_preview)
        self.copy_shortcut.activated.connect(self.copy_selected_table_cells)

        right_hint = QLabel("Выберите таблицу слева для просмотра. Сортировка: клик по заголовку. Копирование: Ctrl+C")
        right_hint.setStyleSheet("color: gray;")
        right_layout.addWidget(right_hint)

        main_splitter.addWidget(right_widget)
        main_splitter.setSizes([450, 950])

    def setup_selection_controls(self, parent_layout):
        """
        Создает панель управления массовым выделением таблиц.
        """
        control_layout = QHBoxLayout()
        
        select_all_btn = QPushButton("Выбрать все")
        select_all_btn.clicked.connect(self.select_all_tables)
        control_layout.addWidget(select_all_btn)
        
        deselect_all_btn = QPushButton("Снять все")
        deselect_all_btn.clicked.connect(self.deselect_all_tables)
        control_layout.addWidget(deselect_all_btn)
        
        control_layout.addStretch()
        
        self.selection_label = QLabel("Выбрано: 0 таблиц")
        control_layout.addWidget(self.selection_label)
        
        parent_layout.addLayout(control_layout)

    def create_tables_treeview(self, parent_layout):
        """
        Создает и настраивает QTreeWidget с чекбоксами для выбора таблиц.
        """
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["", "Наименование таблицы", "Количество записей"])
        self.tree.setColumnWidth(0, 30)
        self.tree.setColumnWidth(1, 350)
        self.tree.setColumnWidth(2, 150)
        self.tree.setRootIsDecorated(False)
        
        # Настраиваем выравнивание
        self.tree.header().setDefaultAlignment(Qt.AlignCenter)
        # Включаем сортировку по клику на заголовок
        self.tree.setSortingEnabled(True)
        self.tree.itemSelectionChanged.connect(self.on_table_selected)
        # Сигнал подключается один раз здесь, а не при каждой загрузке файла
        self.tree.itemChanged.connect(self.on_tree_item_changed)
        
        parent_layout.addWidget(self.tree)

    def on_tree_item_changed(self, item, column):
        """
        Обрабатывает изменение состояния чекбокса.
        """
        if column == 0 and hasattr(item, 'table_name'):
            table_name = item.table_name
            if item.checkState(0) == Qt.Checked:
                self.selected_tables.add(table_name)
            else:
                self.selected_tables.discard(table_name)
            self.update_selection_label()

    def set_file_processor(self, file_processor):
        """
        Устанавливает объект XerFile для доступа к DataFrame в data3.
        """
        self.file_processor = file_processor

    def on_table_selected(self):
        """
        При выборе таблицы в левой части показывает ее содержимое в правой.
        """
        selected_items = self.tree.selectedItems()
        if not selected_items:
            return

        item = selected_items[0]
        table_name = item.text(1)
        if not table_name:
            return

        self.display_table_data(table_name)

    def display_table_data(self, table_name: str):
        """
        Отображает содержимое выбранной таблицы из data3 в правой части.
        """
        if not self.file_processor:
            return
        if table_name not in self.file_processor.data3:
            return

        progress = QProgressDialog(
            f"Загрузка содержимого таблицы: {table_name}",
            None,
            0,
            100,
            self.parent_widget
        )
        progress.setWindowTitle("Загрузка таблицы")
        progress.setCancelButton(None)
        progress.setMinimumDuration(0)
        progress.setValue(0)
        progress.show()
        QApplication.processEvents()

        df = self.file_processor.get_table_data(table_name).copy()
        progress.setValue(25)
        QApplication.processEvents()

        # Избегаем дублирования индекс-колонок в отображении
        if "index" in df.columns:
            df = df.drop(columns=["index"])
        progress.setValue(35)
        QApplication.processEvents()

        self.current_table_df = df
        self._fill_table_preview(df, progress)
        progress.setValue(100)
        progress.close()

    def _fill_table_preview(self, df: pd.DataFrame, progress: QProgressDialog = None):
        """
        Заполняет правую таблицу данными DataFrame.
        """
        # На время заполнения сортировку нужно отключить: иначе после каждого
        # setItem строки переставляются и данные перемешиваются
        self.table_preview.setSortingEnabled(False)
        self.table_preview.clear()
        if df is None or df.empty:
            self.table_preview.setRowCount(0)
            self.table_preview.setColumnCount(0)
            self.table_preview.setSortingEnabled(True)
            return

        columns = [str(col) for col in df.columns]
        self.table_preview.setColumnCount(len(columns))
        self.table_preview.setHorizontalHeaderLabels(columns)
        self.table_preview.setRowCount(len(df))

        total_rows = len(df)
        for row_idx, (_, row) in enumerate(df.iterrows()):
            for col_idx, col_name in enumerate(df.columns):
                value = row[col_name]
                text = "" if pd.isna(value) else str(value)
                self.table_preview.setItem(row_idx, col_idx, QTableWidgetItem(text))

            if progress and total_rows > 0 and (row_idx % 200 == 0 or row_idx == total_rows - 1):
                value = 35 + int((row_idx + 1) / total_rows * 60)
                progress.setValue(min(value, 95))
                QApplication.processEvents()

        self.table_preview.setSortingEnabled(True)
        self.table_preview.resizeColumnsToContents()

    def filter_table_data(self):
        """
        Фильтрация строк правой таблицы по поисковому запросу.
        """
        if self.current_table_df is None or self.current_table_df.empty:
            return

        query = self.table_search_input.text().strip().lower()
        if not query:
            self._fill_table_preview(self.current_table_df)
            return

        mask = self.current_table_df.apply(
            lambda row: row.astype(str).str.lower().str.contains(query, na=False).any(),
            axis=1
        )
        filtered_df = self.current_table_df[mask]
        self._fill_table_preview(filtered_df)

    def copy_selected_table_cells(self):
        """
        Копирует выделенные ячейки правой таблицы в буфер обмена в TSV-формате.
        """
        selected = self.table_preview.selectedIndexes()
        if not selected:
            return

        selected = sorted(selected, key=lambda x: (x.row(), x.column()))
        row_map: Dict[int, Dict[int, str]] = {}
        for idx in selected:
            row = idx.row()
            col = idx.column()
            item = self.table_preview.item(row, col)
            text = item.text() if item else ""
            if row not in row_map:
                row_map[row] = {}
            row_map[row][col] = text

        lines = []
        for row in sorted(row_map.keys()):
            cols = row_map[row]
            min_col = min(cols.keys())
            max_col = max(cols.keys())
            line = [cols.get(col, "") for col in range(min_col, max_col + 1)]
            lines.append("\t".join(line))

        QApplication.clipboard().setText("\n".join(lines))

    def update_selection_label(self):
        """
        Обновляет метку с информацией о количестве выбранных таблиц.
        """
        count = len(self.selected_tables)
        total = len(self.checkboxes)
        self.selection_label.setText(f"Выбрано: {count} из {total} таблиц")

    def select_all_tables(self):
        """
        Выделяет все таблицы в списке.
        """
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setCheckState(0, Qt.Checked)
            if hasattr(item, 'table_name'):
                self.selected_tables.add(item.table_name)
        self.update_selection_label()

    def deselect_all_tables(self):
        """
        Снимает выделение со всех таблиц в списке.
        """
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setCheckState(0, Qt.Unchecked)
            if hasattr(item, 'table_name'):
                self.selected_tables.discard(item.table_name)
        self.update_selection_label()

    def get_selected_tables(self) -> Set[str]:
        """
        Возвращает множество выбранных таблиц.
        """
        return self.selected_tables.copy()

    def update_tables_list(self, tables_data: List[Tuple[str, int]]):
        """
        Обновляет список таблиц на основе данных из XER-файла.
        """
        # Блокируем сигналы на время заполнения, чтобы on_tree_item_changed
        # не вызывался для каждой добавляемой строки
        self.tree.blockSignals(True)
        self.tree.clear()
        self.checkboxes = {}
        self.selected_tables = set()

        # Добавляем новые данные с чекбоксами
        for table_name, row_count in tables_data:
            item = CheckboxTreeWidgetItem(self.tree, table_name)
            item.setText(1, table_name)
            item.setText(2, format_rows_count(row_count))
            item.setCheckState(0, Qt.Checked)
            self.checkboxes[table_name] = item
            self.selected_tables.add(table_name)
        self.tree.blockSignals(False)

        # Обновляем статус
        self.update_selection_label()
        self.status_label.setText(f"Загружено таблиц: {len(tables_data)}")
        self.status_label.setStyleSheet("color: green;")

    def clear_data(self):
        """
        Очищает все данные вкладки и сбрасывает состояние.
        """
        self.tree.clear()
        self.checkboxes = {}
        self.selected_tables = set()
        self.current_table_df = pd.DataFrame()
        self.table_search_input.clear()
        self.table_preview.clear()
        self.table_preview.setRowCount(0)
        self.table_preview.setColumnCount(0)
        self.update_selection_label()
        self.status_label.setText("XER-файл не загружен. Выберите 'Файл → Открыть xer-файл'")
        self.status_label.setStyleSheet("color: blue;")


class WorksTab:
    """
    Вкладка для работы с иерархией работ и связями между задачами по структуре данных DataFrame.
    """

    def __init__(self, parent_widget, file_processor):
        """
        Инициализирует вкладку работ.

        Args:
            parent_widget (QWidget): Родительский виджет для размещения
            file_processor (XerFile): Парсер для доступа к данным XER
        """
        self.parent_widget = parent_widget
        self.file_processor = file_processor
        self.wbs_tree = None
        self.current_task_id = None
        # Дополнительные пользовательские поля для отображения в дереве WBS
        # Список словарей: {"udf_type_id": ..., "label": ...}
        self.extra_udf_types: List[Dict[str, Any]] = []
        # Кэш значений UDF по task_id для ускорения
        # {"task_id": {"udf_type_id": value, ...}, ...}
        self._udf_values_by_task: Dict[str, Dict[Any, Any]] = {}
        # Активный фильтр работ
        self.active_filter = None
        # Полный набор данных TASK (без фильтра), дополненный UDF-колонками
        self._full_task_df = None
        # Множество task_id (str), отображаемых при активном фильтре (None - без фильтра)
        self._visible_task_ids = None
        # Множество wbs_id (str), которые нужно показывать при активном фильтре
        self._visible_wbs_ids = None
        self.setup_ui()

    def setup_ui(self):
        """
        Создает и настраивает весь пользовательский интерфейс вкладки.
        """
        layout = QVBoxLayout(self.parent_widget)
        layout.setContentsMargins(10, 10, 10, 10)

        # Панель поиска и фильтрации
        search_layout = QHBoxLayout()
        search_label = QLabel("Поиск по идентификатору (task_code):")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Введите идентификатор работы...")
        self.search_button = QPushButton("Найти")
        self.search_button.clicked.connect(self.search_task_by_code)
        self.search_input.returnPressed.connect(self.search_task_by_code)
        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_input)
        search_layout.addWidget(self.search_button)
        
        # Кнопка фильтрации
        self.filter_button = QPushButton("Фильтры")
        self.filter_button.clicked.connect(self.open_filter_dialog)
        search_layout.addWidget(self.filter_button)
        
        # Кнопка сброса фильтра
        self.clear_filter_button = QPushButton("Сбросить фильтр")
        self.clear_filter_button.clicked.connect(self.clear_filter)
        self.clear_filter_button.setEnabled(False)
        search_layout.addWidget(self.clear_filter_button)
        
        # Индикатор активного фильтра
        self.filter_status_label = QLabel("")
        self.filter_status_label.setStyleSheet("color: blue; font-weight: bold;")
        search_layout.addWidget(self.filter_status_label)
        
        search_layout.addStretch()
        layout.addLayout(search_layout)
        
        # Основной разделитель (вертикальный)
        main_splitter = QSplitter(Qt.Vertical)
        layout.addWidget(main_splitter)

        # Верхняя часть - дерево работ по WBS
        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.setContentsMargins(0, 0, 0, 0)
        self.setup_wbs_tree_section(top_widget, top_layout)
        main_splitter.addWidget(top_widget)

        # Нижняя часть - предшественники и последователи
        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        self.setup_bottom_section(bottom_widget, bottom_layout)
        main_splitter.addWidget(bottom_widget)
        
        # Устанавливаем пропорции
        main_splitter.setSizes([400, 300])

    def search_task_by_code(self):
        """
        Поиск и переход к задаче по идентификатору (task_code) во вкладке "Работы".
        """
        if not self.file_processor:
            return

        task_code = self.search_input.text().strip()
        if not task_code:
            return

        found = self.navigate_to_task_by_code(task_code)
        if not found:
            self.search_input.selectAll()

    def _update_wbs_header(self):
        """
        Обновляет заголовки колонок дерева WBS с учетом выбранных пользовательских полей.
        """
        base_headers = ["Структура работ", "task_id", "Наименование", "Статус", "Начало", "Окончание"]
        extra_headers = [info.get("label", str(info.get("udf_type_id", ""))) for info in self.extra_udf_types]
        headers = base_headers + extra_headers
        self.wbs_tree.setHeaderLabels(headers)

    def set_extra_udf_types(self, extra_udf_types: List[Dict[str, Any]]):
        """
        Принимает список выбранных пользовательских полей и перестраивает дерево WBS.

        extra_udf_types: список словарей с ключами:
            - udf_type_id
            - label
        """
        self.extra_udf_types = extra_udf_types or []
        # Перестраиваем кэш значений UDF и дерево с новыми колонками
        self._build_udf_values_cache()
        self.build_wbs_tree()

    def _build_udf_values_cache(self):
        """
        Строит кэш значений пользовательских полей для всех операций.
        Выполняется один раз при изменении списка extra_udf_types.
        """
        self._udf_values_by_task = {}

        if not self.extra_udf_types:
            return

        try:
            if "UDFVALUE" not in self.file_processor.data3:
                return

            udfvalue_df = self.file_processor.get_table_data("UDFVALUE")
            if udfvalue_df.empty:
                return

            # Список интересующих типов
            wanted_ids = {str(info["udf_type_id"]) for info in self.extra_udf_types}

            # Фильтруем только нужные типы
            udfvalue_df = udfvalue_df[
                udfvalue_df["udf_type_id"].astype(str).isin(wanted_ids)
            ]

            for _, row in udfvalue_df.iterrows():
                task_id = str(row.get("fk_id"))
                udf_type_id = str(row.get("udf_type_id"))
                if task_id not in self._udf_values_by_task:
                    self._udf_values_by_task[task_id] = {}

                # Находим значение
                value = ""
                for cand in ["udf_text", "udf_number", "udf_date", "udf_value"]:
                    if cand in row and pd.notna(row[cand]) and str(row[cand]) != "":
                        if cand.endswith("_date"):
                            value = self.format_date(str(row[cand]))
                        else:
                            value = str(row[cand])
                        break

                self._udf_values_by_task[task_id][udf_type_id] = value
        except Exception as e:
            print(f"Ошибка при построении кэша пользовательских полей: {e}")

    def _get_udf_values_for_task(self, task_id: str) -> Dict[Any, Any]:
        """
        Возвращает словарь значений пользовательских полей для операции:
            {udf_type_id: value}
        """
        return self._udf_values_by_task.get(str(task_id), {})

    def setup_wbs_tree_section(self, parent_widget, parent_layout):
        """
        Настраивает секцию с иерархическим деревом работ.
        """
        # Заголовок
        title_label = QLabel("Иерархическая структура работ (WBS)")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title_label.setFont(title_font)
        parent_layout.addWidget(title_label)
        
        # Создаем TreeWidget с иерархией
        self.wbs_tree = QTreeWidget()
        self._update_wbs_header()
        self.wbs_tree.setColumnWidth(0, 300)
        self.wbs_tree.setColumnWidth(1, 80)
        self.wbs_tree.setColumnWidth(2, 200)
        self.wbs_tree.setColumnWidth(3, 100)
        self.wbs_tree.setColumnWidth(4, 100)
        self.wbs_tree.setColumnWidth(5, 100)

        # Привязываем выбор работы
        self.wbs_tree.itemSelectionChanged.connect(self.on_task_select)
        # Двойной клик по задаче открывает карточку операции
        self.wbs_tree.itemDoubleClicked.connect(self.on_task_double_clicked)
        # Включаем сортировку по столбцам
        self.wbs_tree.setSortingEnabled(True)
        
        parent_layout.addWidget(self.wbs_tree)

    def setup_bottom_section(self, parent_widget, parent_layout):
        """
        Настраивает нижнюю секцию со связями между работами.
        """
        # Горизонтальный разделитель
        bottom_splitter = QSplitter(Qt.Horizontal)
        parent_layout.addWidget(bottom_splitter)

        # Левая часть - предшественники
        left_group = QGroupBox("Предшественники")
        left_layout = QVBoxLayout(left_group)
        self.setup_predecessors_section(left_group, left_layout)
        bottom_splitter.addWidget(left_group)

        # Правая часть - последователи
        right_group = QGroupBox("Последователи")
        right_layout = QVBoxLayout(right_group)
        self.setup_successors_section(right_group, right_layout)
        bottom_splitter.addWidget(right_group)
        
        # Устанавливаем равные пропорции
        bottom_splitter.setSizes([400, 400])

    def setup_predecessors_section(self, parent_widget, parent_layout):
        """
        Настраивает секцию для отображения предшественников.
        """
        # Таблица предшественников
        self.pred_tree = QTreeWidget()
        self.pred_tree.setHeaderLabels(["task_id", "Идентификатор", "Наименование", "Задержка", "Тип связи", "Начало", "Окончание"])
        self.pred_tree.setColumnWidth(0, 80)
        self.pred_tree.setColumnWidth(1, 80)
        self.pred_tree.setColumnWidth(2, 200)
        self.pred_tree.setColumnWidth(3, 80)
        self.pred_tree.setColumnWidth(4, 100)
        self.pred_tree.setColumnWidth(5, 100)
        self.pred_tree.setColumnWidth(6, 100)
        self.pred_tree.setRootIsDecorated(False)
        self.pred_tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.pred_tree.setSortingEnabled(True)  # Включаем сортировку
        
        parent_layout.addWidget(self.pred_tree)
        
        # Кнопка для перехода к задаче
        button_layout = QHBoxLayout()
        self.pred_navigate_button = QPushButton("Перейти к задаче")
        self.pred_navigate_button.setEnabled(False)
        self.pred_navigate_button.clicked.connect(self.navigate_to_pred_task)
        button_layout.addWidget(self.pred_navigate_button)
        parent_layout.addLayout(button_layout)
        
        # Привязываем выбор строки
        self.pred_tree.itemSelectionChanged.connect(self.on_pred_tree_select)
        
        # Статус предшественников
        self.pred_status = QLabel("Выберите работу для просмотра предшественников")
        self.pred_status.setStyleSheet("color: gray;")
        parent_layout.addWidget(self.pred_status)

    def setup_successors_section(self, parent_widget, parent_layout):
        """
        Настраивает секцию для отображения последователей.
        """
        # Таблица последователей
        self.succ_tree = QTreeWidget()
        self.succ_tree.setHeaderLabels(["task_id", "Идентификатор", "Наименование", "Задержка", "Тип связи", "Начало", "Окончание"])
        self.succ_tree.setColumnWidth(0, 80)
        self.succ_tree.setColumnWidth(1, 80)
        self.succ_tree.setColumnWidth(2, 200)
        self.succ_tree.setColumnWidth(3, 80)
        self.succ_tree.setColumnWidth(4, 100)
        self.succ_tree.setColumnWidth(5, 100)
        self.succ_tree.setColumnWidth(6, 100)
        self.succ_tree.setRootIsDecorated(False)
        self.succ_tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.succ_tree.setSortingEnabled(True)  # Включаем сортировку
        
        parent_layout.addWidget(self.succ_tree)
        
        # Кнопка для перехода к задаче
        button_layout = QHBoxLayout()
        self.succ_navigate_button = QPushButton("Перейти к задаче")
        self.succ_navigate_button.setEnabled(False)
        self.succ_navigate_button.clicked.connect(self.navigate_to_succ_task)
        button_layout.addWidget(self.succ_navigate_button)
        parent_layout.addLayout(button_layout)
        
        # Привязываем выбор строки
        self.succ_tree.itemSelectionChanged.connect(self.on_succ_tree_select)
        
        # Статус последователей
        self.succ_status = QLabel("Выберите работу для просмотра последователей")
        self.succ_status.setStyleSheet("color: gray;")
        parent_layout.addWidget(self.succ_status)

    def build_wbs_tree(self):
        """
        Строит иерархическое дерево работ на основе данных PROJWBS и TASK.
        """
        self.wbs_tree.clear()
        # Обновляем заголовки в соответствии с выбранными пользовательскими полями
        self._update_wbs_header()

        try:
            # Получаем данные WBS и задач
            wbs_df = self.file_processor.get_table_data("PROJWBS")
            task_df = self.file_processor.get_table_data("TASK")

            if wbs_df.empty or task_df.empty:
                print("Нет данных WBS или TASK для построения дерева")
                return

            print(f"Построение дерева из {len(wbs_df)} элементов WBS и {len(task_df)} задач")

            # Создаем словари для быстрого доступа
            wbs_dict = {}
            for idx, row in wbs_df.iterrows():
                wbs_id = str(row.get('wbs_id', ''))
                wbs_dict[wbs_id] = row.to_dict()

            # Группируем задачи по WBS ID
            tasks_by_wbs = {}
            for idx, row in task_df.iterrows():
                wbs_id = str(row.get('wbs_id', ''))
                if wbs_id not in tasks_by_wbs:
                    tasks_by_wbs[wbs_id] = []
                tasks_by_wbs[wbs_id].append(row.to_dict())

            # Находим корневые элементы
                # на подумать: возможно корневые элементы можно найти по полю proj_node_flag
            root_items = []
            for wbs_id, wbs in wbs_dict.items():
                parent_id = str(wbs.get('parent_wbs_id', ''))
                if not parent_id or parent_id == 'None' or parent_id not in wbs_dict:
                    root_items.append(wbs_id)

            print(f"Найдено корневых элементов: {len(root_items)}")

            # При активном фильтре оставляем только отфильтрованные работы
            # и узлы WBS, в ветках которых они находятся (вместе с родителями)
            visible_wbs = None
            if self._visible_task_ids is not None:
                visible_wbs = set()
                for wbs_key in list(tasks_by_wbs):
                    tasks_by_wbs[wbs_key] = [
                        t for t in tasks_by_wbs[wbs_key]
                        if str(t.get('task_id', '')) in self._visible_task_ids
                    ]
                    if not tasks_by_wbs[wbs_key]:
                        continue
                    current = wbs_key
                    while current in wbs_dict and current not in visible_wbs:
                        visible_wbs.add(current)
                        current = str(wbs_dict[current].get('parent_wbs_id', ''))
            self._visible_wbs_ids = visible_wbs

            # Рекурсивно строим дерево
            for root_id in root_items:
                self.add_wbs_node(None, root_id, wbs_dict, tasks_by_wbs)

            # Разворачиваем корневые элементы
            for i in range(self.wbs_tree.topLevelItemCount()):
                self.wbs_tree.topLevelItem(i).setExpanded(True)

            # При фильтре разворачиваем всё дерево: оно содержит только нужные ветки
            if visible_wbs is not None:
                self.wbs_tree.expandAll()

        except Exception as e:
            print(f"Ошибка при построении дерева WBS: {e}")
            import traceback
            traceback.print_exc()

    def add_wbs_node(self, parent_item, wbs_id, wbs_dict, tasks_by_wbs):
        """
        Рекурсивно добавляет узел WBS и его дочерние элементы в дерево.
        """
        wbs = wbs_dict.get(wbs_id)
        if not wbs:
            return

        # При активном фильтре пропускаем ветки без отфильтрованных работ
        if self._visible_wbs_ids is not None and wbs_id not in self._visible_wbs_ids:
            return

        # Получаем название WBS элемента
        wbs_name = wbs.get('wbs_name') or wbs.get('wbs_short_name') or f"WBS_{wbs_id}"

        # Добавляем сам WBS элемент
        wbs_item = SortableTreeWidgetItem(parent_item)
        wbs_item.setText(0, wbs_name)
        wbs_item.setData(0, Qt.UserRole, None)

        
        if parent_item is None:
            self.wbs_tree.addTopLevelItem(wbs_item)

        # Добавляем задачи, относящиеся к этому WBS
        tasks = tasks_by_wbs.get(wbs_id, [])
        for task in tasks:
            task_code = str(task.get('task_code', ''))
            task_id = str(task.get('task_id', ''))
            task_name = task.get('task_name', '')

            # Получаем статус работы
            status_code = task.get('status_code', '')
            status = self.get_task_status_name(status_code)

            # Форматируем даты
            start_date = self.format_date(
                task.get('act_start_date') or
                task.get('early_start_date') or
                task.get('target_start_date')
            )
            end_date = self.format_date(
                task.get('act_end_date') or
                task.get('early_end_date') or
                task.get('target_end_date')
            )

            # Добавляем задачу как дочерний элемент WBS
            task_item = SortableTreeWidgetItem(wbs_item)
            task_item.setText(0, task_code)
            task_item.setText(1, task_id)
            task_item.setText(2, task_name)
            task_item.setText(3, status)
            task_item.setText(4, start_date)
            task_item.setText(5, end_date)
            task_item.setData(1, Qt.UserRole, task_id)  # Сохраняем task_id для поиска

            # Дополнительные колонки для выбранных пользовательских полей
            if self.extra_udf_types:
                udf_values = self._get_udf_values_for_task(task_id)
                for idx, info in enumerate(self.extra_udf_types):
                    col = 6 + idx
                    value = udf_values.get(info["udf_type_id"], "")
                    if value is None:
                        value = ""
                    task_item.setText(col, str(value))

        # Рекурсивно добавляем дочерние WBS элементы
        child_wbs_ids = []
        for child_wbs_id, child_wbs in wbs_dict.items():
            parent_id = str(child_wbs.get('parent_wbs_id', ''))
            if parent_id == wbs_id:
                child_wbs_ids.append(child_wbs_id)

        for child_id in child_wbs_ids:
            self.add_wbs_node(wbs_item, child_id, wbs_dict, tasks_by_wbs)

    def on_task_select(self):
        """
        Обрабатывает выбор работы в дереве WBS.
        """
        selected_items = self.wbs_tree.selectedItems()
        if selected_items:
            item = selected_items[0]
            task_id = item.data(1, Qt.UserRole)  # Получаем task_id из данных
            
            if task_id:
                task_name = item.text(2) if item.columnCount() > 2 else ""
                self.current_task_id = task_id

                print(f"Выбрана работа: {task_id} - {task_name}")

                # Обновляем предшественников и последователей
                self.update_predecessors(task_id)
                self.update_successors(task_id)
            else:
                # Если выбран WBS элемент (без task_id), очищаем нижнюю часть
                self.clear_relationships()

    def on_task_double_clicked(self, item: QTreeWidgetItem, column: int):
        """
        Обрабатывает двойной клик по элементу дерева WBS.

        При двойном клике по задаче открывает карточку операции в отдельном окне.
        """
        if not self.file_processor:
            return

        task_id = item.data(1, Qt.UserRole)
        if task_id:
            # Открываем диалог с деталями операции
            dialog = TaskDetailsDialog(self.parent_widget, self.file_processor, str(task_id))
            dialog.exec()

    def clear_relationships(self):
        """
        Очищает секции предшественников и последователей.
        """
        self.pred_tree.clear()
        self.succ_tree.clear()
        
        self.pred_status.setText("Выберите конкретную работу для просмотра связей")
        self.pred_status.setStyleSheet("color: gray;")
        self.succ_status.setText("Выберите конкретную работу для просмотра связей")
        self.succ_status.setStyleSheet("color: gray;")
        
        # Отключаем кнопки навигации
        self.pred_navigate_button.setEnabled(False)
        self.succ_navigate_button.setEnabled(False)
    
    def on_pred_tree_select(self):
        """
        Обрабатывает выбор строки в таблице предшественников.
        """
        selected_items = self.pred_tree.selectedItems()
        self.pred_navigate_button.setEnabled(len(selected_items) > 0)
    
    def on_succ_tree_select(self):
        """
        Обрабатывает выбор строки в таблице последователей.
        """
        selected_items = self.succ_tree.selectedItems()
        self.succ_navigate_button.setEnabled(len(selected_items) > 0)
    
    def navigate_to_pred_task(self):
        """
        Переходит к выбранной задаче-предшественнику в основном дереве WBS.
        """
        selected_items = self.pred_tree.selectedItems()
        if selected_items:
            item = selected_items[0]
            task_id = item.text(0)  # task_id в первой колонке
            if task_id:
                self.navigate_to_task_in_tree(str(task_id))
    
    def navigate_to_succ_task(self):
        """
        Переходит к выбранной задаче-последователю в основном дереве WBS.
        """
        selected_items = self.succ_tree.selectedItems()
        if selected_items:
            item = selected_items[0]
            task_id = item.text(0)  # task_id в первой колонке
            if task_id:
                self.navigate_to_task_in_tree(str(task_id))
    
    def navigate_to_task_in_tree(self, task_id):
        """
        Находит и выделяет задачу в дереве WBS по task_id.
        """
        def find_task_recursive(parent_item, target_task_id):
            """Рекурсивно ищет задачу в дереве."""
            if parent_item is None:
                # Ищем в корневых элементах
                for i in range(self.wbs_tree.topLevelItemCount()):
                    item = self.wbs_tree.topLevelItem(i)
                    found = find_task_recursive(item, target_task_id)
                    if found:
                        return found
            else:
                # Проверяем текущий элемент
                item_task_id = parent_item.data(1, Qt.UserRole)
                if item_task_id and str(item_task_id) == str(target_task_id):
                    return parent_item
                
                # Рекурсивно ищем в дочерних элементах
                for i in range(parent_item.childCount()):
                    child = parent_item.child(i)
                    found = find_task_recursive(child, target_task_id)
                    if found:
                        return found
            return None
        
        # Ищем задачу в дереве
        task_item = find_task_recursive(None, task_id)
        
        if task_item:
            # Разворачиваем все родительские узлы
            parent = task_item.parent()
            while parent:
                parent.setExpanded(True)
                parent = parent.parent()
            
            # Выделяем найденную задачу
            self.wbs_tree.setCurrentItem(task_item)
            self.wbs_tree.scrollToItem(task_item)
            
            # Триггерим событие выбора
            self.on_task_select()
            
            print(f"Переход к задаче {task_id} выполнен")
        else:
            print(f"Задача {task_id} не найдена в дереве")

    def navigate_to_task_by_code(self, task_code: str) -> bool:
        """
        Находит и выделяет задачу в дереве WBS по идентификатору (task_code).

        Используется для поиска из главного окна приложения.
        """

        def find_task_by_code(parent_item, target_code: str):
            """Рекурсивно ищет задачу по task_code в дереве."""
            if parent_item is None:
                # Ищем в корневых элементах
                for i in range(self.wbs_tree.topLevelItemCount()):
                    item = self.wbs_tree.topLevelItem(i)
                    found = find_task_by_code(item, target_code)
                    if found:
                        return found
            else:
                # Проверяем текущий элемент (task_code хранится в колонке 0)
                if parent_item.text(0) == target_code:
                    return parent_item

                # Рекурсивно ищем в дочерних элементах
                for i in range(parent_item.childCount()):
                    child = parent_item.child(i)
                    found = find_task_by_code(child, target_code)
                    if found:
                        return found
            return None

        # Ищем задачу в дереве
        task_item = find_task_by_code(None, task_code)

        if task_item:
            # Разворачиваем все родительские узлы
            parent = task_item.parent()
            while parent:
                parent.setExpanded(True)
                parent = parent.parent()

            # Выделяем найденную задачу
            self.wbs_tree.setCurrentItem(task_item)
            self.wbs_tree.scrollToItem(task_item)

            # Триггерим событие выбора, чтобы обновить предшественников/последователей
            self.on_task_select()

            print(f"Переход к задаче с кодом {task_code} выполнен")
            return True

        print(f"Задача с кодом {task_code} не найдена в дереве")
        return False

    def get_predecessors_from_data(self, task_id):
        """
        Получает предшественников для выбранной работы из таблицы TASKPRED.
        """
        predecessors = self.file_processor.predecessors(str(task_id))
        print(f'Таблица предшественников. Тип данных: {type(predecessors)}')
        print(f"Всего найдено предшественников: {len(predecessors)}")
        print(predecessors)
        return predecessors

    def get_successors_from_data(self, task_id):
        """
        Получает последователей для выбранной работы из таблицы TASKPRED.
        """
        successors = self.file_processor.successors(str(task_id))
        print(f'Таблица последователей. Тип данных: {type(successors)}')
        print(f"Всего найдено последователей: {len(successors)}")
        print(successors)
        return successors

    def format_duration(self, hours):
        """
        Форматирует длительность из часов в рабочие дни.
        """
        try:
            if not hours:
                return "0d"
            hours_float = float(hours)
            if hours_float == 0:
                return "0d"

            days = hours_float / 8.0
            if days.is_integer():
                return f"{int(days)}d"
            else:
                return f"{days:.1f}d"
        except (ValueError, TypeError):
            return "0d"

    def get_link_type_name(self, link_type):
        """
        Возвращает сокращенное название типа связи.
        PR_FS -> ФС, PR_FF -> ФФ, SS -> СС, SF -> СФ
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

    def get_task_status_name(self, status_code):
        """
        Возвращает читаемое название статуса работы.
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

    def load_tasks_data(self):
        """
        Загружает данные работ и строит дерево WBS.
        """
        self.build_wbs_tree()

    def format_date(self, date_str):
        """
        Форматирует дату из XER-формата в формат ДД.ММ.ГГГГ.
        """
        if not date_str:
            return ""

        try:
            # Извлекаем дату (убираем время если есть)
            if ' ' in date_str:
                date_part = date_str.split(' ')[0]
            else:
                date_part = date_str
            
            # Парсим дату в формате ГГГГ-ММ-ДД
            if '-' in date_part:
                parts = date_part.split('-')
                if len(parts) == 3:
                    year, month, day = parts
                    # Форматируем в ДД.ММ.ГГГГ
                    return f"{day}.{month}.{year}"
            
            # Если формат не распознан, возвращаем как есть
            return date_part
        except Exception as e:
            print(f"Ошибка форматирования даты '{date_str}': {e}")
            return date_str

    def update_predecessors(self, task_id):
        """
        Обновляет список предшественников для выбранной работы.
        """
        self.pred_tree.clear()
        self.pred_navigate_button.setEnabled(False)
        
        print('Получаем список предшественников')
        predecessors_df = self.get_predecessors_from_data(task_id)
        print('Список предшественников получен')
        print(f"Размер DataFrame предшественников: {predecessors_df.shape}")

        if not predecessors_df.empty and len(predecessors_df) > 0:
            print(f"Найдено {len(predecessors_df)} предшественников")

            for _, row in predecessors_df.iterrows():
                item = SortableTreeWidgetItem(self.pred_tree)
                item.setText(0, str(row.get('task_id', '')))
                item.setText(1, str(row.get('task_code', '')))
                item.setText(2, str(row.get('task_name', '')))
                item.setText(3, str(row.get('lag_hr_cnt', '')))
                # Форматируем тип связи через get_link_type_name
                pred_type = str(row.get('pred_type', ''))
                item.setText(4, self.get_link_type_name(pred_type))
                # Добавляем даты начала и окончания
                start_date = self.format_date(
                    row.get('early_start_date') or
                    row.get('act_start_date') or
                    row.get('target_start_date') or ''
                )
                end_date = self.format_date(
                    row.get('early_end_date') or
                    row.get('act_end_date') or
                    row.get('target_end_date') or ''
                )
                item.setText(5, start_date)
                item.setText(6, end_date)
            
            self.pred_status.setText(f"Найдено предшественников: {len(predecessors_df)}")
            self.pred_status.setStyleSheet("color: green;")
        else:
            print("Предшественники не найдены или DataFrame пустой")
            self.pred_status.setText("Предшественники не найдены")
            self.pred_status.setStyleSheet("color: gray;")

    def update_successors(self, task_id):
        """
        Обновляет список последователей для выбранной работы.
        """
        self.succ_tree.clear()
        self.succ_navigate_button.setEnabled(False)
        
        print('Получаем список последователей')
        successors_df = self.get_successors_from_data(task_id)
        print('Список последователей получен')
        print(f"Размер DataFrame последователей: {successors_df.shape}")

        if not successors_df.empty and len(successors_df) > 0:
            print(f"Найдено {len(successors_df)} последователей")

            for _, row in successors_df.iterrows():
                item = SortableTreeWidgetItem(self.succ_tree)
                item.setText(0, str(row.get('task_id', '')))
                item.setText(1, str(row.get('task_code', '')))
                item.setText(2, str(row.get('task_name', '')))
                item.setText(3, str(row.get('lag_hr_cnt', '')))
                # Форматируем тип связи через get_link_type_name
                pred_type = str(row.get('pred_type', ''))
                item.setText(4, self.get_link_type_name(pred_type))
                # Добавляем даты начала и окончания
                start_date = self.format_date(
                    row.get('early_start_date') or
                    row.get('act_start_date') or
                    row.get('target_start_date') or ''
                )
                end_date = self.format_date(
                    row.get('early_end_date') or
                    row.get('act_end_date') or
                    row.get('target_end_date') or ''
                )
                item.setText(5, start_date)
                item.setText(6, end_date)
            
            self.succ_status.setText(f"Найдено последователей: {len(successors_df)}")
            self.succ_status.setStyleSheet("color: green;")
        else:
            print("Последователи не найдены или DataFrame пустой")
            self.succ_status.setText("Последователи не найдены")
            self.succ_status.setStyleSheet("color: gray;")

    def open_filter_dialog(self):
        """
        Открывает диалог настройки фильтров.
        """
        if not self.file_processor:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self.parent_widget, "Внимание", "Сначала откройте XER-файл")
            return
        
        from modules.filter_dialog import FilterDialog
        
        dialog = FilterDialog(self.parent_widget, self.file_processor, self.active_filter)
        if dialog.exec() == QDialog.Accepted:
            self.active_filter = dialog.get_filter_set()
            self.apply_filter()
    
    def apply_filter(self):
        """
        Применяет активный фильтр к данным и перестраивает дерево.
        """
        if not self.active_filter or len(self.active_filter) == 0:
            # Если фильтр пустой, сбрасываем
            self.clear_filter()
            return
        
        try:
            # Сохраняем полный набор данных, если еще не сохранен
            from modules.filters import load_udf_fields, add_udf_columns
            load_udf_fields(self.file_processor)
            base_df = self.file_processor.get_table_data("TASK")
            used_fields = {c.field for c in self.active_filter.conditions}
            # Исходная таблица TASK не меняется; UDF-колонки добавляются в копию
            self._full_task_df = add_udf_columns(self.file_processor, base_df, used_fields)
            
            # Применяем фильтр
            filtered_task_ids = self.active_filter.get_filtered_task_ids(self._full_task_df)
            
            if not filtered_task_ids:
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.information(
                    self.parent_widget,
                    "Результат фильтрации",
                    "Ни одна работа не соответствует условиям фильтра"
                )
                return
            
            # Временно заменяем данные TASK отфильтрованными
            self._visible_task_ids = {str(tid) for tid in filtered_task_ids}
            
            # data3['TASK'] намеренно не подменяем: иначе сохранение XER и карточки теряют работы
            
            # Перестраиваем дерево
            self.build_wbs_tree()
            
            # Обновляем статус фильтра и активируем кнопку сброса
            self.filter_status_label.setText(f"Фильтр активен: {len(filtered_task_ids)} работ")
            self.clear_filter_button.setEnabled(True)
            
        except Exception as e:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(
                self.parent_widget,
                "Ошибка",
                f"Ошибка при применении фильтра: {str(e)}"
            )
            print(f"Ошибка применения фильтра: {e}")
            import traceback
            traceback.print_exc()
    
    def clear_filter(self):
        """
        Сбрасывает фильтр и восстанавливает полный набор данных.
        """
        self._full_task_df = None
        self._visible_task_ids = None
        self._visible_wbs_ids = None
        self.clear_filter_button.setEnabled(False)
        
        self.active_filter = None
        self.filter_status_label.setText("")
        
        # Перестраиваем дерево
        self.build_wbs_tree()

    def get_filtered_task_ids(self):
        """
        Возвращает множество task_id (str) работ, прошедших активный фильтр,
        или None, если фильтр не применен.
        """
        if self.active_filter is None or self._visible_task_ids is None:
            return None
        return set(self._visible_task_ids)

    def clear_data(self):
        """
        Очищает все данные вкладки и сбрасывает состояние.
        """
        self.wbs_tree.clear()
        self.clear_relationships()
        self.current_task_id = None
        self._visible_task_ids = None
        self._visible_wbs_ids = None
        self.active_filter = None
        self._full_task_df = None
        self.filter_status_label.setText("")


class TaskDetailsDialog(QDialog):
    """
    Диалоговое окно с карточкой операции.

    Отображает:
    - Основную информацию из таблицы TASK (вкладка "Основная информация")
    - Все пользовательские поля из таблиц UDFVALUE и UDFTYPE (вкладка "Пользовательские поля")
    
    Все значения доступны для копирования через QLineEdit (read-only).
    """

    def __init__(self, parent, file_processor: "XerFile", task_id: str):
        super().__init__(parent)
        self.file_processor = file_processor
        self.task_id = task_id

        self.setWindowTitle(f"Карточка операции (task_id={task_id})")
        self.resize(800, 600)

        main_layout = QVBoxLayout(self)

        # Заголовок
        self.title_label = QLabel("")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        main_layout.addWidget(self.title_label)

        # Виджет вкладок
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        # Вкладка 1: Основная информация
        main_info_widget = QWidget()
        main_info_layout = QFormLayout(main_info_widget)
        main_info_layout.setContentsMargins(10, 10, 10, 10)
        self.tab_widget.addTab(main_info_widget, "Основная информация")

        # Поля основной информации (QLineEdit для копирования)
        self.field_widgets = {}
        for field in [
            "task_code",
            "task_name",
            "status_code",
            "task_type",
            "wbs_id",
            "target_drtn_hr_cnt",
            "remain_drtn_hr_cnt",
            "target_start_date",
            "target_end_date",
            "early_start_date",
            "early_end_date",
            "late_start_date",
            "late_end_date",
            "act_start_date",
            "act_end_date",
            "expect_end_date",
            "cstr_type",
            "cstr_date",
        ]:
            line_edit = QLineEdit("")
            line_edit.setReadOnly(True)
            line_edit.setStyleSheet("QLineEdit { background-color: #f0f0f0; }")
            self.field_widgets[field] = line_edit
            main_info_layout.addRow(self._get_friendly_label(field) + ":", line_edit)

        # Вкладка 2: Пользовательские поля
        udf_widget = QWidget()
        udf_layout = QVBoxLayout(udf_widget)
        udf_layout.setContentsMargins(10, 10, 10, 10)
        self.tab_widget.addTab(udf_widget, "Пользовательские поля")

        self.udf_table = QTableWidget()
        self.udf_table.setColumnCount(4)
        self.udf_table.setHorizontalHeaderLabels(["Поле", "Значение", "Тип", "ID типа"])
        self.udf_table.setColumnWidth(0, 250)
        self.udf_table.setColumnWidth(1, 250)
        self.udf_table.setColumnWidth(2, 150)
        self.udf_table.setColumnWidth(3, 80)
        self.udf_table.horizontalHeader().setStretchLastSection(True)
        self.udf_table.verticalHeader().setVisible(False)
        self.udf_table.setSortingEnabled(True)
        self.udf_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.udf_table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.udf_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.udf_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.udf_table.customContextMenuRequested.connect(self._show_udf_context_menu)
        udf_layout.addWidget(self.udf_table)

        # Хоткей для копирования выделенных ячеек в таблице UDF
        self.udf_copy_shortcut = QShortcut(QKeySequence("Ctrl+C"), self.udf_table)
        self.udf_copy_shortcut.activated.connect(self._copy_udf_selection)

        udf_hint = QLabel("Копирование: выделите ячейки и нажмите Ctrl+C, либо правая кнопка мыши → меню копирования")
        udf_hint.setStyleSheet("color: gray;")
        udf_layout.addWidget(udf_hint)

        # Кнопка закрытия
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        main_layout.addLayout(button_layout)

        self._load_data()

    def _get_friendly_label(self, field_name: str) -> str:
        """
        Возвращает человекочитаемое имя поля TASK.
        """
        mapping = {
            "task_code": "Идентификатор",
            "task_name": "Наименование",
            "status_code": "Статус",
            "task_type": "Тип операции",
            "wbs_id": "WBS ID",
            "target_start_date": "План. начало",
            "target_end_date": "План. окончание",
            "early_start_date": "Раннее начало",
            "early_end_date": "Раннее окончание",
            "late_start_date": "Позднее начало",
            "late_end_date": "Позднее окончание",
            "act_start_date": "Факт. начало",
            "act_end_date": "Факт. окончание",
            "expect_end_date": "Ожидаемое окончание",
            "cstr_type": "Тип ограничения",
            "cstr_date": "Дата ограничения",
            "target_drtn_hr_cnt": "Длительность плановая",
            "remain_drtn_hr_cnt": "Длительность оставшаяся",
        }
        return mapping.get(field_name, field_name)

    def _format_date(self, date_str: str) -> str:
        """
        Использует ту же логику форматирования даты, что и в WorksTab.
        """
        if not date_str:
            return ""
        try:
            if " " in date_str:
                date_part = date_str.split(" ")[0]
            else:
                date_part = date_str
            if "-" in date_part:
                parts = date_part.split("-")
                if len(parts) == 3:
                    year, month, day = parts
                    return f"{day}.{month}.{year}"
            return date_part
        except Exception:
            return date_str

    @staticmethod
    def _format_duration_hours(hours) -> str:
        """
        Форматирует длительность из часов в рабочие дни (8 ч = 1 д), например: "5 д (40 ч)".
        """
        if hours is None or pd.isna(hours) or str(hours).strip() == "":
            return ""
        try:
            hours_f = float(hours)
        except (ValueError, TypeError):
            return str(hours)
        days = hours_f / 8.0
        days_text = str(int(days)) if days.is_integer() else f"{days:.1f}"
        hours_text = str(int(hours_f)) if hours_f.is_integer() else f"{hours_f:.1f}"
        return f"{days_text} д ({hours_text} ч)"

    @staticmethod
    def _get_constraint_name(cstr_type) -> str:
        """
        Возвращает читаемое название типа ограничения P6.
        """
        if cstr_type is None or pd.isna(cstr_type) or str(cstr_type).strip() == "":
            return ""
        mapping = {
            "CS_MSO": "Начать в",
            "CS_MSOA": "Начать не ранее",
            "CS_MSOB": "Начать не позднее",
            "CS_MEO": "Закончить в",
            "CS_MEOA": "Закончить не ранее",
            "CS_MEOB": "Закончить не позднее",
            "CS_ALAP": "Как можно позже",
            "CS_MANDSTART": "Обязательное начало",
            "CS_MANDFIN": "Обязательное окончание",
        }
        code = str(cstr_type)
        return mapping.get(code, code)

    def _show_udf_context_menu(self, pos):
        """
        Контекстное меню таблицы пользовательских полей с вариантами копирования.
        """
        index = self.udf_table.indexAt(pos)
        menu = QMenu(self.udf_table)

        act_value = menu.addAction("Копировать значение")
        act_value.setEnabled(index.isValid())
        act_selection = menu.addAction("Копировать выделенное")
        act_selection.setEnabled(bool(self.udf_table.selectedIndexes()))
        act_rows = menu.addAction("Копировать строки целиком")
        act_rows.setEnabled(bool(self.udf_table.selectedIndexes()))
        menu.addSeparator()
        act_all = menu.addAction("Копировать всю таблицу")
        act_all.setEnabled(self.udf_table.rowCount() > 0)

        chosen = menu.exec(self.udf_table.viewport().mapToGlobal(pos))
        if chosen == act_value and index.isValid():
            item = self.udf_table.item(index.row(), index.column())
            QApplication.clipboard().setText(item.text() if item else "")
        elif chosen == act_selection:
            self._copy_udf_selection()
        elif chosen == act_rows:
            self._copy_udf_rows(selected_only=True)
        elif chosen == act_all:
            self._copy_udf_rows(selected_only=False)

    def _copy_udf_rows(self, selected_only: bool = True):
        """
        Копирует строки таблицы пользовательских полей целиком (TSV).
        selected_only=False копирует всю таблицу.
        """
        if selected_only:
            rows = sorted({idx.row() for idx in self.udf_table.selectedIndexes()})
        else:
            rows = list(range(self.udf_table.rowCount()))
        if not rows:
            return
        lines = []
        for row in rows:
            cells = []
            for col in range(self.udf_table.columnCount()):
                item = self.udf_table.item(row, col)
                cells.append(item.text() if item else "")
            lines.append("\t".join(cells))
        QApplication.clipboard().setText("\n".join(lines))

    def _copy_udf_selection(self):
        """
        Копирует выделенные ячейки таблицы пользовательских полей в буфер обмена (TSV).
        Если выделена одна ячейка, копируется только её значение.
        """
        selected = self.udf_table.selectedIndexes()
        if not selected:
            return

        row_map: Dict[int, Dict[int, str]] = {}
        for idx in selected:
            item = self.udf_table.item(idx.row(), idx.column())
            row_map.setdefault(idx.row(), {})[idx.column()] = item.text() if item else ""

        lines = []
        for row in sorted(row_map.keys()):
            cols = row_map[row]
            min_col, max_col = min(cols), max(cols)
            lines.append("\t".join(cols.get(c, "") for c in range(min_col, max_col + 1)))

        QApplication.clipboard().setText("\n".join(lines))

    def _load_data(self):
        """
        Загружает данные по операции и заполняет UI.
        """
        try:
            # --- Данные TASK ---
            task_df = self.file_processor.get_table_data("TASK")
            task_row = task_df[task_df["task_id"] == str(self.task_id)]
            if task_row.empty:
                return
            task_row = task_row.iloc[0]

            # Заголовок
            task_code = str(task_row.get("task_code", ""))
            task_name = str(task_row.get("task_name", ""))
            self.title_label.setText(f"{task_code} – {task_name}")

            # Заполняем основные поля
            for field, label in self.field_widgets.items():
                value = task_row.get(field, "")
                if value is None or pd.isna(value):
                    value = ""
                if field.endswith("_date") and value:
                    value = self._format_date(str(value))
                elif field in ("target_drtn_hr_cnt", "remain_drtn_hr_cnt"):
                    value = self._format_duration_hours(value)
                elif field == "cstr_type":
                    value = self._get_constraint_name(value)
                if field == "status_code" and hasattr(self.file_processor, "data3"):
                    # Пытаемся использовать ту же функцию статусов, что и в WorksTab
                    # (но она там, поэтому здесь оставляем код статуса как есть)
                    pass
                label.setText(str(value) if value is not None else "")

            # --- Пользовательские поля (UDFVALUE + UDFTYPE) ---
            if "UDFVALUE" in self.file_processor.data3 and "UDFTYPE" in self.file_processor.data3:
                udfvalue_df = self.file_processor.get_table_data("UDFVALUE")
                udftype_df = self.file_processor.get_table_data("UDFTYPE")

                # Все значения для данной операции
                udf_for_task = udfvalue_df[udfvalue_df["fk_id"] == str(self.task_id)]

                # На время заполнения сортировку отключаем, иначе строки перемешиваются
                self.udf_table.setSortingEnabled(False)
                self.udf_table.setRowCount(0)

                for _, row in udf_for_task.iterrows():
                    udf_type_id = row.get("udf_type_id")
                    type_row = udftype_df[udftype_df["udf_type_id"] == udf_type_id]
                    type_row = type_row.iloc[0] if not type_row.empty else None

                    # Имя поля
                    field_name = ""
                    for cand in ["udf_type_label", "udf_type_name", "udf_short_name", "udf_type_id"]:
                        if type_row is not None and cand in type_row and pd.notna(type_row[cand]):
                            field_name = str(type_row[cand])
                            break
                    if not field_name:
                        field_name = str(udf_type_id)

                    # Значение (ищем первое непустое среди типичных колонок)
                    value = ""
                    for cand in ["udf_text", "udf_number", "udf_date", "udf_value"]:
                        if cand in row and pd.notna(row[cand]) and str(row[cand]) != "":
                            if cand.endswith("_date"):
                                value = self._format_date(str(row[cand]))
                            else:
                                value = str(row[cand])
                            break

                    # Тип (описание типа поля, если доступно)
                    type_desc = ""
                    for cand in ["table_name", "udf_catg_name", "super_flag"]:
                        if type_row is not None and cand in type_row and pd.notna(type_row[cand]):
                            type_desc = str(type_row[cand])
                            break

                    row_idx = self.udf_table.rowCount()
                    self.udf_table.insertRow(row_idx)
                    for col_idx, text in enumerate([field_name, value, type_desc, str(udf_type_id)]):
                        self.udf_table.setItem(row_idx, col_idx, QTableWidgetItem(text))

        except Exception as e:
            print(f"Ошибка при загрузке данных карточки операции: {e}")
        finally:
            self.udf_table.setSortingEnabled(True)
