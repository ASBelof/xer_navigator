# НЕОБХОДИМА ДОРАБОТКА:

import os
import sys

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QStatusBar, QMessageBox, QFileDialog,
    QMenuBar, QMenu, QDialog, QProgressDialog
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QKeySequence, QShortcut, QAction, QIcon

# Импорты из наших модулей
from modules import TablesTab, WorksTab, XerFile, open_file
from utils import validate_xer_file, format_file_size, format_number, format_rows_count


def resource_path(relative_path: str) -> str:
    """
    Возвращает абсолютный путь к ресурсу (например, иконке).

    Работает как при обычном запуске из исходников,
    так и в собранном через PyInstaller приложении.
    """
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


ICON_PATH = resource_path("icon.png")


class TabbedApp(QMainWindow):
    """
    Главный класс приложения.

    Отвечает за создание и управление основным окном приложения,
    координацию работы всех модулей и обработку пользовательских взаимодействий.

    Attributes:
        xer_file (XerFile): Экземпляр парсера XER-файлов
        tab_widget (QTabWidget): Виджет вкладок основного интерфейса
        tables_tab (TablesTab): Вкладка для работы с таблицами XER-файла
        works_tab (WorksTab): Вкладка для работы с иерархией работ и связями
        status_bar (QStatusBar): Строка статуса для отображения информации
    """

    def __init__(self):
        """
        Инициализирует главное приложение.
        """
        super().__init__()
        self.setWindowTitle("XER File Analyzer")
        self.setWindowIcon(QIcon(ICON_PATH))
        self.setGeometry(100, 100, 1400, 900)
        
        # Инициализируем парсер и компоненты GUI
        self.xer_file = None
        self.setup_menu()
        self.setup_ui()
        self.setup_status_bar()

    def setup_menu(self):
        """
        Создает и настраивает главное меню приложения.

        Содержит меню "Файл" с операциями:
        - Открыть xer-файл (Ctrl+O)
        - Сохранить xer-файл (Ctrl+S)
        - Закрыть файл (Ctrl+W)
        - Экспорт в xlsx (Ctrl+E)
        - Выход (Ctrl+Q)
        """
        menubar = self.menuBar()

        # Меню "Файл"
        file_menu = menubar.addMenu("Файл")
        
        # Открыть xer-файл
        open_action = QAction("Открыть xer-файл", self)
        open_action.setShortcut(QKeySequence("Ctrl+O"))
        open_action.triggered.connect(self.open_xer_file)
        file_menu.addAction(open_action)
        
        # Сохранить xer-файл
        save_action = QAction("Сохранить xer-файл", self)
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(self.save_xer_file)
        file_menu.addAction(save_action)
        
        # Закрыть файл
        close_action = QAction("Закрыть файл", self)
        close_action.setShortcut(QKeySequence("Ctrl+W"))
        close_action.triggered.connect(self.close_file)
        file_menu.addAction(close_action)
        
        file_menu.addSeparator()

        # Выход
        exit_action = QAction("Выход", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.exit_app)
        file_menu.addAction(exit_action)
        
        # Меню "Вид"
        view_menu = menubar.addMenu("Вид")
        
        # Диаграмма ганта
        gantt_action = QAction("Диаграмма ганта", self)
        gantt_action.triggered.connect(self.show_gantt_chart)
        view_menu.addAction(gantt_action)
        
        # Пользовательские поля
        custom_fields_action = QAction("Пользовательские поля", self)
        custom_fields_action.triggered.connect(self.show_custom_fields)
        view_menu.addAction(custom_fields_action)

        # Меню "Сервис"
        service_menu = menubar.addMenu("Сервис")

        # Экспорт в xlsx
        export_action = QAction("Экспорт в xlsx", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self.export_to_xlsx)
        service_menu.addAction(export_action)

        # Усечь по перечню ID
        cut_by_ids_action = QAction("Усечь по перечню ID", self)
        cut_by_ids_action.triggered.connect(self.cut_by_ids)
        service_menu.addAction(cut_by_ids_action)

        # Сохранить xer-файл по фильтру
        save_by_filter_action = QAction("Сохранить xer-файл по фильтру", self)
        save_by_filter_action.triggered.connect(self.save_xer_by_filter)
        service_menu.addAction(save_by_filter_action)

        # Поиск петель
        find_loops_action = QAction("Поиск петель", self)
        find_loops_action.triggered.connect(self.loops)
        service_menu.addAction(find_loops_action)

        # Создание xer-файла по данным из excel
        xlsx_to_xer_builder = QAction("Создание xer-файла по данным excel", self)
        service_menu.addAction(xlsx_to_xer_builder)

    def setup_ui(self):
        """
        Инициализирует весь пользовательский интерфейс.

        Создает:
        - Виджет вкладок (QTabWidget)
        - Вкладку "Таблицы" для управления таблицами XER-файла
        - Вкладку "Работы" для отображения иерархии и связей задач
        - Строку статуса для отображения информации об операциях
        """
        # Создаем центральный виджет
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Создаем основной layout
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # Создаем TabWidget
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)
        
        # Создаем виджеты для вкладок
        self.workspd_widget = QWidget()
        self.tables_widget = QWidget()
        
        self.tab_widget.addTab(self.workspd_widget, 'Работы')
        self.tab_widget.addTab(self.tables_widget, 'Таблицы')
        
        # Инициализируем компоненты вкладок
        self.tables_tab = TablesTab(self.tables_widget)
        self.works_tab_pd = WorksTab(self.workspd_widget, self.xer_file)

    def open_xer_file(self):
        """
        Открывает и загружает XER-файл в приложение.

        Process:
        1. Отображает диалог выбора файла
        2. Проверяет валидность XER-файла
        3. Парсит содержимое файла через XerFile
        4. Обновляет интерфейс вкладок полученными данными
        5. Отображает информацию о загруженном файле

        Raises:
            Shows error QMessageBox при неудачной загрузке
        """
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Открыть xer-файл",
            "",
            "XER files (*.xer);;All files (*.*)"
        )
        
        if file_path:
            progress = QProgressDialog("Загрузка XER файла...", None, 0, 100, self)
            progress.setWindowTitle("Пожалуйста, подождите")
            progress.setCancelButton(None)
            progress.setMinimumDuration(0)
            progress.setValue(0)
            progress.show()
            QApplication.processEvents()
            try:
                # Проверяем, что это действительно XER файл
                progress.setLabelText("Проверка формата файла...")
                progress.setValue(15)
                QApplication.processEvents()
                if not validate_xer_file(file_path):
                    progress.close()
                    QMessageBox.critical(
                        self,
                        "Ошибка",
                        "Выбранный файл не является корректным XER-файлом"
                    )
                    return
                
                progress.setLabelText("Чтение и разбор XER файла...")
                progress.setValue(45)
                QApplication.processEvents()
                self.xer_file = open_file(file_path)

                progress.setLabelText("Подготовка вкладок...")
                progress.setValue(65)
                QApplication.processEvents()
                self.tables_tab.set_file_processor(self.xer_file)
                self.works_tab_pd.file_processor = self.xer_file

                progress.setLabelText("Построение дерева работ...")
                progress.setValue(80)
                QApplication.processEvents()
                self.works_tab_pd.build_wbs_tree()

                progress.setLabelText("Загрузка списка таблиц...")
                progress.setValue(92)
                QApplication.processEvents()
                self.tables_tab.update_tables_list(self.xer_file.get_table_list())
                #self.loops() # проверка петель при открытии файла
                progress.setValue(100)
                progress.close()

            except Exception as e:
                progress.close()
                QMessageBox.critical(
                    self,
                    "Ошибка",
                    f"Ошибка при открытии файла: {str(e)}"
                )

    def save_xer_file(self):
        """
        Сохраняет выбранные таблицы в новый XER-файл.

        Process:
        1. Проверяет наличие открытого файла
        2. Получает список выбранных таблиц из TablesTab
        3. Отображает диалог сохранения файла
        4. Сохраняет данные через XerFile
        5. Уведомляет пользователя о результате

        Note:
            Сохраняет только таблицы, отмеченные чекбоксами на вкладке "Таблицы"
        """
        # QMessageBox.information(self, "Информация", "Эта функция ещё в разработке")

        if not self.xer_file or not self.xer_file.file_path:
            QMessageBox.information(self, "Внимание", "Сначала откройте XER-файл")
            return

        # Получаем выбранные таблицы
        selected_tables = self.tables_tab.get_selected_tables()

        if not selected_tables:
            QMessageBox.information(self, "Внимание", "Выберите хотя бы одну таблицу для сохранения")
            return

        # Сохраняем файл
        if self.xer_file.save_xer_d3(selected_tables):
            QMessageBox.information(self, "Успех", "Файл успешно сохранен с выбранными таблицами")
        else:
            QMessageBox.warning(self, "Ошибка", "Не удалось сохранить файл")

    def loops(self):
        if not self.xer_file:
            QMessageBox.information(self, "Внимание", "Сначала откройте XER-файл")
            return

        try:
            found_loops = self.xer_file.find_loops()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при поиске петель: {str(e)}")
            return

        if not found_loops:
            QMessageBox.information(self, "Успех", "Выбранный проект не содержит петель")
        else:
            QMessageBox.warning(self, "Внимание", "В проекте имеются петли!")

    def exit_app(self):
        """
        Безопасно завершает работу приложения.

        Process:
        1. Запрашивает подтверждение выхода
        2. Закрывает открытый файл (если есть)
        3. Завершает главный цикл Qt
        """
        reply = QMessageBox.question(
            self,
            "Выход",
            "Вы уверены, что хотите выйти?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            if self.xer_file:
                self.xer_file.close()
            self.close()

    def cut_by_ids(self):

        if self.xer_file:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Открыть список идентификаторов",
                "",
                "XLSX files (*.xlsx)"
            )

            print(file_path)
        else:
            QMessageBox.information(
                self,
                "XER-файл не открыт",
                "Для выполнения функции откройте XER-файл!"
            )
            return

        if file_path:
            try:
                print('Вызов функции extract')
                cutted_xer = self.xer_file.extract(file_path)
                print('Пробую сохранить файл')
                if cutted_xer.save_xer_d3():
                    QMessageBox.information(
                        self,
                        "XER-файл сохранен",
                        "XER-файл сохранен"
                    )
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Ошибка",
                    f"Ошибка при усечении файла: {str(e)}"
                )

    def save_xer_by_filter(self):
        """
        Сохраняет xer-файл, состоящий только из работ, прошедших активный фильтр.

        Список отфильтрованных работ передается в ту же функцию усечения
        (XerFile.extract_by_codes), что используется в "Усечь по перечню ID".
        """
        if not self.xer_file:
            QMessageBox.information(
                self,
                "XER-файл не открыт",
                "Для выполнения функции откройте XER-файл!"
            )
            return

        filtered_ids = self.works_tab_pd.get_filtered_task_ids()
        if not filtered_ids:
            QMessageBox.information(
                self,
                "Внимание",
                "Для выполнения данной функции выберите фильтры"
            )
            return

        try:
            task_df = self.xer_file.get_table_data('TASK')
            task_codes = (
                task_df.loc[task_df['task_id'].astype(str).isin(filtered_ids), 'task_code']
                .astype(str).str.strip().tolist()
            )
            cutted_xer = self.xer_file.extract_by_codes(task_codes)
            if cutted_xer.save_xer_d3():
                QMessageBox.information(
                    self,
                    "XER-файл сохранен",
                    "XER-файл сохранен"
                )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Ошибка",
                f"Ошибка при сохранении файла по фильтру: {str(e)}"
            )

    def setup_status_bar(self):
        """
        Создает и настраивает строку статуса в нижней части окна.

        Отображает:
        - Текущий статус операций
        - Информацию о загруженном файле
        - Сообщения об ошибках и успешных операциях
        """
        self.statusBar().showMessage("Готово к работе")

    def close_file(self):
        """
        Закрывает текущий XER-файл и очищает интерфейс.

        Process:
        1. Закрывает соединение с файлом в XerFile
        2. Очищает данные на вкладке "Таблицы"
        3. Очищает данные на вкладке "Работы"
        4. Сбрасывает строку статуса
        """
        if self.xer_file:
            self.tables_tab.clear_data()
            self.tables_tab.set_file_processor(None)
            self.works_tab_pd.clear_data()
            self.works_tab_pd.file_processor = None
            self.xer_file.close()
            # Сбрасываем ссылку, чтобы остальные действия видели, что файл не открыт
            self.xer_file = None
            self.statusBar().showMessage("Файл закрыт. Готов к загрузке нового файла.")

    def export_to_xlsx(self):
        """
        Экспортирует выбранные на вкладке "Таблицы" таблицы в xlsx-файл.

        Process:
        1. Проверяет наличие открытого файла и выбранных таблиц
        2. Запрашивает путь сохранения (по умолчанию - рядом с xer-файлом)
        3. Экспортирует таблицы через XerFile.export_to_xlsx
        """
        if not self.xer_file:
            QMessageBox.warning(self, "Внимание", "Сначала откройте xer-файл")
            return

        selected_tables = self.tables_tab.get_selected_tables()
        if not selected_tables:
            QMessageBox.information(self, "Внимание", "Выберите хотя бы одну таблицу для экспорта")
            return

        default_path = ""
        if self.xer_file.file_path:
            default_path = os.path.splitext(self.xer_file.file_path)[0] + ".xlsx"

        path_to_excel, _ = QFileDialog.getSaveFileName(
            self,
            "Экспорт в xlsx",
            default_path,
            "Excel files (*.xlsx)"
        )
        if not path_to_excel:
            return
        if not path_to_excel.lower().endswith(".xlsx"):
            path_to_excel += ".xlsx"

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.xer_file.export_to_xlsx(selected_tables, path_to_excel)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Ошибка", f"Не удалось выполнить экспорт: {str(e)}")
            return
        QApplication.restoreOverrideCursor()
        QMessageBox.information(self, "Успех", f"Данные экспортированы в файл:\n{path_to_excel}")

    def show_gantt_chart(self):
        """
        Отображает диаграмму Ганта.

        Note:
            Функция в разработке.
        """
        QMessageBox.information(self, "Информация", "Функция диаграммы Ганта в разработке")

    def show_custom_fields(self):
        """
        Открывает окно выбора пользовательских полей для операций (TASK)
        и отображает выбранные поля в основном дереве работ.
        """
        if not self.xer_file:
            QMessageBox.information(self, "Внимание", "Сначала откройте XER-файл")
            return

        # Импортируем диалог выбора пользовательских полей из отдельного модуля
        from modules.udf_selector_dialog import UdfFieldsSelectorDialog

        dialog = UdfFieldsSelectorDialog(self, self.xer_file)
        if dialog.exec() == QDialog.Accepted:
            selected_udf_types = dialog.get_selected_udf_types()
            # Передаем выбор во вкладку работ для отображения в главном окне
            if hasattr(self.works_tab_pd, "set_extra_udf_types"):
                self.works_tab_pd.set_extra_udf_types(selected_udf_types)


def main():
    """Основная функция приложения"""
    app = QApplication([])
    app.setApplicationName("XER File Analyzer")
    app.setWindowIcon(QIcon(ICON_PATH))

    # Windows: отдельный AppUserModelID, чтобы в панели задач отображалась
    # иконка приложения, а не иконка python.exe
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "xer_file_analyzer.app"
            )
        except Exception:
            pass
    
    window = TabbedApp()
    window.show()
    
    app.exec()

if __name__ == "__main__":
    main()
