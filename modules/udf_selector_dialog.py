from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget,
    QTreeWidgetItem, QPushButton, QAbstractItemView
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from typing import List, Dict, Any
import pandas as pd


class UdfFieldsSelectorDialog(QDialog):
    """
    Диалог выбора пользовательских полей, относящихся к операциям (TASK).

    Отображает все поля из UDFTYPE (фильтр по таблице TASK, если доступно),
    позволяет выбрать их с помощью чекбоксов.
    """

    def __init__(self, parent, file_processor: "XerFile"):
        super().__init__(parent)
        self.file_processor = file_processor
        self._selected_udf_types: List[Dict[str, Any]] = []

        self.setWindowTitle("Выбор пользовательских полей (TASK)")
        self.resize(600, 400)

        main_layout = QVBoxLayout(self)

        title_label = QLabel("Выберите пользовательские поля, которые нужно отобразить в дереве работ")
        title_font = QFont()
        title_font.setPointSize(11)
        title_font.setBold(True)
        title_label.setFont(title_font)
        main_layout.addWidget(title_label)

        # Дерево с чекбоксами
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Поле", "Таблица", "Категория", "ID типа"])
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.NoSelection)
        self.tree.setColumnWidth(0, 250)
        self.tree.setColumnWidth(1, 120)
        self.tree.setColumnWidth(2, 120)
        self.tree.setColumnWidth(3, 80)
        # Включаем сортировку по заголовкам
        self.tree.setSortingEnabled(True)
        main_layout.addWidget(self.tree)

        # Кнопки
        buttons_layout = QHBoxLayout()
        self.btn_select_all = QPushButton("Выбрать все")
        self.btn_clear_all = QPushButton("Снять все")
        self.btn_ok = QPushButton("OK")
        self.btn_cancel = QPushButton("Отмена")

        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_clear_all.clicked.connect(self._clear_all)
        self.btn_ok.clicked.connect(self._on_ok)
        self.btn_cancel.clicked.connect(self.reject)

        buttons_layout.addWidget(self.btn_select_all)
        buttons_layout.addWidget(self.btn_clear_all)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.btn_ok)
        buttons_layout.addWidget(self.btn_cancel)
        main_layout.addLayout(buttons_layout)

        self._load_udf_types()

    def _load_udf_types(self):
        """
        Загружает все пользовательские поля из UDFTYPE, относящиеся к TASK.
        """
        try:
            if "UDFTYPE" not in self.file_processor.data3:
                return

            udftype_df = self.file_processor.get_table_data("UDFTYPE")

            # Фильтр только по полям, относящимся к задачам (TASK), если есть колонка table_name
            if "table_name" in udftype_df.columns:
                mask = udftype_df["table_name"].astype(str).str.upper() == "TASK"
                udftype_df = udftype_df[mask]

            for _, row in udftype_df.iterrows():
                udf_type_id = row.get("udf_type_id")

                # Имя поля
                field_name = ""
                for cand in ["udf_type_label", "udf_type_name", "udf_short_name", "udf_type_id"]:
                    if cand in row and pd.notna(row[cand]):
                        field_name = str(row[cand])
                        break
                if not field_name:
                    field_name = str(udf_type_id)

                table_name = str(row.get("table_name", ""))
                category = str(row.get("udf_catg_name", ""))

                item = QTreeWidgetItem(self.tree)
                item.setText(0, field_name)
                item.setText(1, table_name)
                item.setText(2, category)
                item.setText(3, str(udf_type_id))
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(0, Qt.Unchecked)

        except Exception as e:
            print(f"Ошибка при загрузке списка пользовательских полей: {e}")

    def _select_all(self):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setCheckState(0, Qt.Checked)

    def _clear_all(self):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setCheckState(0, Qt.Unchecked)

    def _on_ok(self):
        """
        Собирает выбранные поля и закрывает диалог.
        """
        selected: List[Dict[str, Any]] = []
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.checkState(0) == Qt.Checked:
                udf_type_id = item.text(3)
                label = item.text(0)
                selected.append(
                    {
                        "udf_type_id": udf_type_id,
                        "label": label,
                    }
                )

        self._selected_udf_types = selected
        self.accept()

    def get_selected_udf_types(self) -> List[Dict[str, Any]]:
        """
        Возвращает список выбранных пользовательских полей.
        """
        return self._selected_udf_types

