# НЕОБХОДИМА ДОРАБОТКА:


from PySide6.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QStatusBar, QMessageBox, QFileDialog,
    QMenuBar, QMenu, QLineEdit, QPushButton, QDialog
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QKeySequence, QShortcut, QAction

# Импорты из наших модулей
from modules import TablesTab, WorksTab, XerFile, open_file
from utils import validate_xer_file, format_file_size, format_number, format_rows_count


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

        # Панель поиска по идентификатору (task_code)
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
        main_layout.addLayout(search_layout)
        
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
            try:
                # Проверяем, что это действительно XER файл
                if not validate_xer_file(file_path):
                    QMessageBox.critical(
                        self,
                        "Ошибка",
                        "Выбранный файл не является корректным XER-файлом"
                    )
                    return
                
                self.xer_file = open_file(file_path)
                self.works_tab_pd.file_processor = self.xer_file
                self.works_tab_pd.build_wbs_tree()
                self.tables_tab.update_tables_list(self.xer_file.get_table_list())
                #self.loops() # проверка петель при открытии файла

            except Exception as e:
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

        if not self.xer_file.file_path:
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
        # Сохраняем файл
        if self.xer_file.find_loops() == []:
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
                cutted_xer.save_xer_d3()
                QMessageBox.information(
                    self,
                    "XER-файл сохранен",
                    f"XER-файл сохранен"
                )
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Ошибка",
                    f"Ошибка при открытии файла: {str(e)}"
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
            self.xer_file.close()
            self.works_tab_pd.clear_data()
            self.statusBar().showMessage("Файл закрыт. Готов к загрузке нового файла.")

    def export_to_xlsx(self):
        """
        Подготавливает функционал для экспорта данных в Excel.

        Note:
            В текущей реализации отображает уведомление о том,
            что функция находится в разработке.
        """
        if not self.xer_file:
            QMessageBox.warning(self, "Внимание", "Сначала откройте xer-файл")
            return

        # Здесь будет логика экспорта
        QMessageBox.information(self, "Инфо", "Функция экспорта в разработке")

    def search_task_by_code(self):
        """
        Поиск и переход к задаче по идентификатору (task_code) из главного окна.
        """
        if not self.xer_file:
            QMessageBox.information(self, "Внимание", "Сначала откройте XER-файл")
            return

        task_code = self.search_input.text().strip()
        if not task_code:
            QMessageBox.information(self, "Информация", "Введите идентификатор работы (task_code)")
            return

        # Переключаемся на вкладку "Работы"
        index = self.tab_widget.indexOf(self.workspd_widget)
        if index != -1:
            self.tab_widget.setCurrentIndex(index)

        # Выполняем поиск в дереве работ
        found = self.works_tab_pd.navigate_to_task_by_code(task_code)
        if not found:
            QMessageBox.information(
                self,
                "Информация",
                f"Работа с идентификатором '{task_code}' не найдена"
            )
        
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
    
    window = TabbedApp()
    window.show()
    
    app.exec()

if __name__ == "__main__":
    main()
