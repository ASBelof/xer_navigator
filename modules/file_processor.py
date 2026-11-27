import os
import pandas as pd
from pandas.io.excel import ExcelWriter
from io import StringIO
from typing import Union, List
import networkx as nx
# from PySide6.QtWidgets import QFileDialog

pd.set_option('display.max_rows', 100)
pd.set_option('display.max_columns', 100)

# добавить функцию по формированию xer файла по списку работ
# добавить функцию по формированию excel из xer файла
# добавить функцию проверки циклов (петель)
# добавить функцию возврата списка последователей
# создание других классов TASK, PROJWBS для работы непосредственно с таблицами
# добавить функцию для актуализации дат по работам


class XerFile:
    '''
    Основной класс, объект которого содержит все данные из импортированного XER.
    Объект создается функцией open_file.
    
    Основные атрибуты:
        file_path (str) - путь к импортированному xer-файлу; по умолчанию - пустая строка;
        data (list) - данные импортированного xer-файла в виде списка строк;
        data2 (dict) - данные импортированного xer-файла в виде словаря (ключ - наименование таблицы, 
                                                                         значение - список словарей (каждый словарь - одна запись из таблицы));
        data3 (dict) - данные импортированного xer-файла в виде словаря (ключ - наименование таблицы,
                                                                         значение - массив в формате DataFrame);
        columns (dict) - словарь, в котором ключ - наименование таблицы, значение - список наименований столбцов данной таблицы)
    '''
    
    file_path = ''
    def __init__(self, file_path, data, data2, data3, columns):
        self.file_path = file_path
        self.data = data # используется только для первой строки
        self.data2 = data2
        self.data3 = data3
        self.columns = columns

    def __repr__(self):
        return f'Файл {self.file_path}\nКоличество таблиц - {len(self.data2)}'
    
    def tables(self) -> list:
        '''
        Возвращает список таблиц xer файла

        '''
        
        tables = []
        if self:
            for i in self.data3:
                tables.append(i)
                # print(i)
            return tables
        else:
            print('xer файл не загружен')
            pass
        
    def get_table_list(self) -> list[tuple[str, int]]:
        """
        Возвращает список всех таблиц с количеством записей.

        Returns:
            List[Tuple[str, int]]: Список кортежей (имя_таблицы, количество_записей)

        Note:
            Таблицы сортируются по имени в алфавитном порядке
        """

        table_list = []
        for table_name in self.data3:
            table_list.append((table_name, len(self.data3[table_name])))
        table_list.sort(key=lambda x: x[0])
        return table_list

    def get_table_data(self, table_name: str):
        """
        Возвращает данные конкретной таблицы (DtaFrame)

        Args:
            table_name (str): Имя таблицы для получения данных

        Returns:
            DataFrame - отдельная таблица xer-файла в формает DataFrame

        Note:
            Если таблица не найдена, возвращает пустой список
        """

        return self.data3[table_name]

    def save_xer_d3(self, selected_tables: list = None):
        '''
        Сохранение xer файла.

        Parameters
        ----------
        selected_tables : list, optional
            DESCRIPTION. The default is None.

        Returns
        -------
        bool
            True - успешно сохранено, False - ошибка или отмена
        '''
        if not self:
            print('Ошибка! XER-файл не выбран!')
            return False

        from PySide6.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getSaveFileName(
            parent=None,
            caption="Сохранить XER файл",
            dir="",
            filter="XER файлы (*.xer);;Все файлы (*.*)"
        )

        if not file_path:
            print('Сохранение отменено пользователем')
            return False

        try:
            path_to_new_xer = file_path
            print(f'Путь для сохранения: {path_to_new_xer}')

            if os.path.exists(path_to_new_xer):
                print('Удаление существующего файла с именем', os.path.basename(path_to_new_xer))
                os.remove(path_to_new_xer)

            if selected_tables is None:
                selected_tables = self.tables()

            # запись первой строки
            if self.data:
                pd.read_csv(StringIO(self.data[0])).to_csv(
                    path_to_new_xer,
                    encoding='cp1251',
                    index=False,
                    mode='a',
                    lineterminator='\n'
                )

            # запись основных данных
            for table_name, df in self.data3.items():
                if table_name in selected_tables:
                    df_tbl_name = pd.read_csv(StringIO(table_name))
                    df_tbl_name.insert(loc=0, column='%T', value='')
                    df_tbl_name.to_csv(
                        path_to_new_xer,
                        encoding='cp1251',
                        sep='\t',
                        index=False,
                        mode='a',
                        lineterminator='\n'
                    )

                    df.to_csv(
                        path_to_new_xer,
                        encoding='cp1251',
                        sep='\t',
                        index=False,
                        mode='a',
                        lineterminator='\n'
                    )

            pd.read_csv(StringIO('%E')).to_csv(
                path_to_new_xer,
                encoding='cp1251',
                sep='\t',
                index=False,
                mode='a'
            )

            print(f'Файл успешно сохранен: {path_to_new_xer}')
            return True  # ← ЯВНЫЙ ВОЗВРАТ True ПРИ УСПЕХЕ

        except Exception as e:
            print(f'Ошибка при сохранении: {e}')
            return False  # ← ВОЗВРАТ False ПРИ ОШИБКЕ

    def export_to_xlsx(self, selected_tables=None, path_to_excel: str = None) -> bool:
        """
        Экспортирует таблицы xer-файла в xlsx (одна таблица - один лист).

        Args:
            selected_tables: таблицы для экспорта (по умолчанию - все)
            path_to_excel: путь к результирующему xlsx; если не задан,
                файл создается рядом с исходным xer

        Returns:
            bool: True при успешном экспорте

        Raises:
            ValueError: если нет данных или не выбрано ни одной существующей таблицы
        """
        from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

        if not self.data3:
            raise ValueError('XER-файл не загружен')

        if not path_to_excel:
            if not self.file_path:
                raise ValueError('Не указан путь для сохранения xlsx')
            path_to_excel = os.path.splitext(self.file_path)[0] + '.xlsx'

        if selected_tables is None:
            selected_tables = self.tables()
        selected_tables = set(selected_tables)

        tables_to_export = [name for name in self.data3 if name in selected_tables]
        if not tables_to_export:
            raise ValueError('Не выбрано ни одной таблицы для экспорта')

        # максимум строк на листе Excel (1 048 576) минус строка заголовка
        max_rows = 1048575

        # mode="w" перезаписывает существующий файл
        with ExcelWriter(path_to_excel, engine='openpyxl', mode='w') as writer:
            for table_name in tables_to_export:
                df = self.data3[table_name].copy()

                # Удаляем символы, недопустимые для xlsx (управляющие, \x00 и т.п.)
                for col in df.columns:
                    if df[col].dtype == object:
                        df[col] = df[col].apply(
                            lambda x: ILLEGAL_CHARACTERS_RE.sub('', x) if isinstance(x, str) else x
                        )

                total_rows = len(df)
                if total_rows <= max_rows:
                    df.to_excel(writer, sheet_name=table_name[:31], index=False)
                else:
                    # Разбиваем на несколько листов
                    parts = -(-total_rows // max_rows)
                    for i in range(parts):
                        start_idx = i * max_rows
                        end_idx = (i + 1) * max_rows
                        df.iloc[start_idx:end_idx].to_excel(
                            writer,
                            sheet_name=f"{table_name[:28]}_{i + 1}",
                            index=False
                        )

        print(f'Экспорт завершен: {path_to_excel}')
        return True

    def predecessors(self, id) -> pd.DataFrame:
        '''
        Возвращает датафрейм предшественников по task_id работы.
            1. Формируется тадлица TASKPRED с записями по заданному task_id.
            2. Отбираются только нужные столбцы.
            3. Полученный массив дополняется данными из таблицы TASK.

        Parameters
        ----------
        id : TYPE
            DESCRIPTION.

        Returns
        -------
        list
            DESCRIPTION.

        '''
        df = self.get_table_data('TASKPRED')
        df = df[df['task_id'] == str(id)]
        df = df[['pred_task_id', 'pred_type', 'lag_hr_cnt']]
        df = pd.merge(
            df,
            self.get_table_data('TASK'),
            left_on = 'pred_task_id',
            right_on = 'task_id',
            how = 'left'
            )
        return df

    def successors (self, id) -> pd.DataFrame:
        '''
        Возвращает датафрейм последователей по task_id работы

        Parameters
        ----------
        id : TYPE
            DESCRIPTION.

        Returns
        -------
        list
            DESCRIPTION.

        '''
        df = self.get_table_data('TASKPRED')
        df = df[df['pred_task_id'] == str(id)]
        df = df[['task_id', 'pred_type', 'lag_hr_cnt']]
        df = pd.merge(
            df,
            self.get_table_data('TASK'),
            left_on = 'task_id',
            right_on = 'task_id',
            how = 'left',
            suffixes=(None, '_suc')
            )
        return df
    
    # def all_predecessors (self, t_code): версия 1
    #     '''Возвращает всех предшественников по цепочке по task_code работы'''
    #     print('Задан ID -', t_code)
    #     tbl_task = self.get_table_data('TASK')
    #     t_id = tbl_task[tbl_task['task_code'] == t_code]['task_id'].squeeze()
    #     print('task_code -', t_id)
    #     preds = self.predecessors(int(t_id))
    #     list_of_predids = []
    #     list_of_predids_to_add = []
    #     list_of_predids = preds['task_id'].tolist()
        
    #     tbl_preds = self.get_table_data('TASKPRED')
    #     print('Первый проход - определяется первый список предшественников')
    #     tbl_preds_prom = tbl_preds[tbl_preds['task_id'].isin(list_of_predids)] #промежуточный
    #     list_of_predids_to_add = tbl_preds_prom['pred_task_id'].tolist()
    #     list_of_predids = list_of_predids + list_of_predids_to_add
    #     print('Проход циклом')
    #     while True:
    #         tbl_preds_prom = tbl_preds[tbl_preds['task_id'].isin(list_of_predids_to_add)]
    #         print(len(tbl_preds_prom))
    #         if len(tbl_preds_prom) == 0:
    #             print('Проход циклом завершен')
    #             break
                
    #         list_of_predids_to_add = tbl_preds_prom['pred_task_id'].tolist()
    #         print(list_of_predids_to_add)
    #         list_of_predids = list_of_predids + list_of_predids_to_add
                
    #     tbl_task = tbl_task[tbl_task['task_id'].isin(list_of_predids)]
        
    #     return tbl_task


    # def all_predecessors(self, t_code): версия 2
    #     '''Возвращает всех предшественников по цепочке по task_code работы'''
    #     print('Задан ID -', t_code)
    #     tbl_task = self.get_table_data('TASK')
    #     t_id = tbl_task[tbl_task['task_code'] == t_code]['task_id'].squeeze()
    #     print('task_code -', t_id)
        
    #     preds = self.predecessors(int(t_id))
    #     list_of_predids = preds['task_id'].tolist()
        
    #     tbl_preds = self.get_table_data('TASKPRED')
    #     print('Первый проход - определяется первый список предшественников')
    #     tbl_preds_prom = tbl_preds[tbl_preds['task_id'].isin(list_of_predids)]
    #     list_of_predids_to_add = tbl_preds_prom['pred_task_id'].tolist()
    #     list_of_predids = list_of_predids + list_of_predids_to_add
        
    #     print('Проход циклом')
    #     while True:
    #         tbl_preds_prom = tbl_preds[tbl_preds['task_id'].isin(list_of_predids_to_add)]
    #         print(len(tbl_preds_prom))
    #         if len(tbl_preds_prom) == 0:
    #             print('Проход циклом завершен')
    #             break
            
    #         new_preds = tbl_preds_prom['pred_task_id'].tolist()
    #         # print(new_preds)
            
    #         # Проверяем, были ли уже добавлены эти предшественники
    #         # Если все уже есть, значит мы замкнули цикл
    #         all_already_added = all(pred in list_of_predids for pred in new_preds)
    #         if all_already_added:
    #             print('Обнаружен цикл в зависимостях, завершаем')
    #             break
            
    #         list_of_predids_to_add = new_preds
    #         list_of_predids = list_of_predids + new_preds
        
    #     tbl_task = tbl_task[tbl_task['task_id'].isin(list_of_predids)]
    #     return tbl_task


    def all_predecessors(self, t_code): #версия 2
        '''
        Возвращает всех предшественников по цепочке по task_code работы (DataFrame - отфильтрованная таблица TASK)
        '''
        
        print('Задан ID -', t_code)
        # Работаем с копией, чтобы не менять исходный DataFrame
        tbl_task = self.get_table_data('TASK').copy()
        tbl_task['task_id'] = tbl_task['task_id'].astype(int)
        t_id = tbl_task[tbl_task['task_code'] == t_code]['task_id'].squeeze()
        print('task_id -', t_id)
        
        graph = self.make_graph()
        
        preds = list(nx.ancestors(graph, t_id))
        print(preds)
        
        tbl_task = tbl_task[tbl_task['task_id'].isin(preds)]
        return tbl_task


    # ------------------------------------------------------------------
    # Сетевая фильтрация: предшественники / последователи
    # ------------------------------------------------------------------

    def get_graph(self, refresh: bool = False):
        """
        Возвращает граф связей (кэшируется, чтобы не перестраивать при каждом фильтре).

        Args:
            refresh: True - принудительно перестроить граф
        """
        if refresh or getattr(self, '_graph_cache', None) is None:
            if 'TASKPRED' in self.data3:
                self._graph_cache = self.make_graph()
            else:
                self._graph_cache = nx.DiGraph()
        return self._graph_cache

    def get_task_id_by_code(self, task_code: str):
        """
        Возвращает task_id (int) по task_code или None, если работа не найдена.
        Сравнение без учета регистра и лишних пробелов.
        """
        df = self.data3['TASK']
        code = str(task_code).strip().lower()
        matches = df[df['task_code'].astype(str).str.strip().str.lower() == code]
        if matches.empty:
            return None
        return int(matches.iloc[0]['task_id'])

    def get_network_task_ids(self, task_code: str, direction: str = 'pred',
                             max_depth: int = None, include_self: bool = True) -> set:
        """
        Возвращает множество task_id (int) работы и всех ее предшественников
        или последователей по цепочке.

        Args:
            task_code: идентификатор работы (task_code)
            direction: 'pred' - предшественники, 'succ' - последователи,
                       'both' - и те и другие
            max_depth: ограничение глубины (None - без ограничений)
            include_self: включать ли саму работу в результат

        Raises:
            ValueError: если работа с таким task_code не найдена
        """
        t_id = self.get_task_id_by_code(task_code)
        if t_id is None:
            raise ValueError(f'Работа с идентификатором "{task_code}" не найдена')

        graph = self.get_graph()
        result = set()

        if t_id in graph:
            if direction in ('pred', 'both'):
                if max_depth is None:
                    result |= nx.ancestors(graph, t_id)
                else:
                    result |= set(nx.single_source_shortest_path_length(
                        graph.reverse(copy=False), t_id, cutoff=max_depth)) - {t_id}
            if direction in ('succ', 'both'):
                if max_depth is None:
                    result |= nx.descendants(graph, t_id)
                else:
                    result |= set(nx.single_source_shortest_path_length(
                        graph, t_id, cutoff=max_depth)) - {t_id}

        if include_self:
            result.add(t_id)
        return result

    def all_successors(self, t_code):
        """
        Возвращает всех последователей по цепочке по task_code работы
        (DataFrame - отфильтрованная таблица TASK). Аналог all_predecessors.
        """
        ids = self.get_network_task_ids(t_code, 'succ', include_self=False)
        tbl_task = self.get_table_data('TASK')
        return tbl_task[tbl_task['task_id'].astype(int).isin(ids)]

    def find_loops (self):
        """Функция для проверки наличия петель в прокте.
    
        В случае наличия петель, расчет расписания невозможен.
        Бывает, что при расчете расписания перечень петель не выводится ни на экран, ни в лог.
        Данная функция позволяет выявить все петли.
        
        Используется функция make_graph
        """
        
        DG = self.make_graph()
        
        cycles = list(nx.simple_cycles(DG))
        loopsid=[]
        # Работаем с копией, чтобы не менять исходный DataFrame TASK во всем приложении.
        task_df = self.data3['TASK'].set_index('task_id', drop=False)
        for i in cycles:
            print(i)
            a=[]
            for y in i:
                a.append(task_df.loc[str(y)]['task_code'])
                #print (y)
            loopsid.append(a)
            print(a)
        print (cycles)
        
        return loopsid


    def make_graph (self):
        """
        Функция для формирования графа из объекта XerFile

        Returns
        -------
        None
        
        """
        DG = nx.DiGraph()
        df = self.data3['TASKPRED']
        edge_list = list(zip(df['pred_task_id'].astype(int), df['task_id'].astype(int))) #здесь формируется список кортежей
        DG.add_edges_from(edge_list)
        return DG

    def get_root_wbs_ids (self) -> List:
        df_projwbs = self.data3['PROJWBS']
        root_wbs_ids = df_projwbs[
            (df_projwbs['proj_node_flag']=='Y') |
            (df_projwbs['parent_wbs_id'].isna())
            ]['wbs_id'].to_list()
        return root_wbs_ids

    def get_wbs_with_parents(self, wbs_ids: Union[str, int, List[Union[str, int]]]) -> pd.DataFrame:
        """
        Извлекает из таблицы PROJWBS строки по указанным wbs_id и все их родительские строки,
        включая корневой элемент проекта (с proj_node_flag = 'Y').
        
        Parameters:
        -----------
        df_projwbs : pd.DataFrame
            DataFrame с данными таблицы PROJWBS
        wbs_ids : Union[str, int, List[Union[str, int]]]
            Один или список идентификаторов wbs_id
        
        Returns:
        --------
        pd.DataFrame
            Новый DataFrame, содержащий указанные строки и все их родительские строки
            до корневого элемента проекта (proj_node_flag = 'Y')
        """
        # выбираем из xer файла таблицу PROJWBS
        df_projwbs = self.data3['PROJWBS']
        
        # Преобразуем входной параметр в список, если передан один идентификатор
        if not isinstance(wbs_ids, list):
            wbs_ids = [wbs_ids]
        
        # Преобразуем все wbs_id в строковый тип для безопасного сравнения
        wbs_ids = [str(id) for id in wbs_ids]
               
        # Множество для хранения всех найденных wbs_id, включая исходные
        all_wbs_ids = set(wbs_ids)
        
        # промежуточное вспомогательное множество для хранения родительских id
        # в начальный момент равен исходному множеству
        parent_wbs_ids = all_wbs_ids
        
        # определяем корневые элементы
        root_ids = self.get_root_wbs_ids()
        
        while True:
            parent_wbs_ids = set((df_projwbs[df_projwbs['wbs_id'].isin(parent_wbs_ids)])['parent_wbs_id'])
            all_wbs_ids.update(parent_wbs_ids)
            if parent_wbs_ids == root_ids or parent_wbs_ids == set():
                break
        
        # Фильтруем исходный DataFrame по собранным ID
        result_df = df_projwbs[df_projwbs['wbs_id'].astype(str).isin(all_wbs_ids)].copy()
        
        # Сортируем результат по seq_num для сохранения иерархического порядка
        # result_df = result_df.sort_values('seq_num')

        print('Возврат функции get_wbs_with_parents')
        return result_df

    def extract (self, file_path: str):
        '''
        Создание "обрезанного" XER-файла.
        Принимает Excel-файл со списком task_code.
        Создает новый XER-объект только с:
            - выбранными работами (TASK);
            - связями между ними, если они есть в исходном xer-файле;
            - связанными пользовательскими полями (UDFVALUE, UDFTYPE);
            - WBS структурой, в которую входят выбранные работы.
            
        Атрибут file_path (str) - путь к excel файлу с перечнем идентификаторов операций (task_code)
        '''
        
        print('Открываю эксельку со списком id')
        # dtype=str: коды вида 1001 не должны превращаться в числа (int/float)
        spl_tasks_list = pd.read_excel(file_path, header=None, dtype=str)
        print('Превращаю её в список')
        task_list = spl_tasks_list[0].dropna().astype(str).str.strip().tolist()
        print(f'Кол-во идентификаторов в списке - {len(task_list)}шт.')

        return self.extract_by_codes(task_list)

    def extract_by_codes(self, task_list: List[str]):
        '''
        Создание "обрезанного" XER-объекта по списку task_code.
        Общая функция для усечения по Excel-файлу (extract) и по фильтру.

        Атрибут task_list (list) - список идентификаторов операций (task_code)
        '''

        # создание пустого словаря для дальнейшего внесения в него таблиц
        tables_dict = {}
        
        # копирование в словарь таблиц, которые не меняются
        # (справочные таблицы копируются, только если они есть в исходном файле)
        for static_table in ['PROJECT', 'CALENDAR', 'CURRTYPE', 'OBS', 'SCHEDOPTIONS']:
            if static_table in self.data3:
                tables_dict[static_table] = self.data3[static_table]
        print(f'Неизменяемые таблицы скопированы')

        # формирование таблицы TASK
        table_task = self.data3['TASK'][
            self.data3['TASK']['task_code'].isin(task_list)
            ]
        if table_task.empty:
            raise ValueError('Ни один идентификатор из списка не найден в таблице TASK')
        tables_dict['TASK'] = table_task
        print(f'Таблица TASK сформирована')

        # формирование таблицы TASKPRED
        task_ids = table_task['task_id'].tolist()
        
        if 'TASKPRED' in self.data3:
            table_taskpred = self.data3['TASKPRED'][
                (self.data3['TASKPRED']['task_id'].isin(task_ids)) &
                (self.data3['TASKPRED']['pred_task_id'].isin(task_ids))
                ]
            tables_dict['TASKPRED'] = table_taskpred
            print(f'Таблица TASKPRED сформирована')

        # формирование таблиц UDFVALUE и UDFTYPE
        if 'UDFVALUE' in self.data3:
            table_udfvalue = self.data3['UDFVALUE'][
                self.data3['UDFVALUE']['fk_id'].isin(task_ids)
                ]
            # fk_id в UDFVALUE может относиться не только к TASK (WBS, проекты и т.д.),
            # поэтому оставляем только поля, объявленные в UDFTYPE для таблицы TASK
            if 'UDFTYPE' in self.data3 and 'table_name' in self.data3['UDFTYPE'].columns:
                udftype_all = self.data3['UDFTYPE']
                task_udf_type_ids = udftype_all[udftype_all['table_name'] == 'TASK']['udf_type_id']
                table_udfvalue = table_udfvalue[
                    table_udfvalue['udf_type_id'].isin(task_udf_type_ids)
                    ]
            tables_dict['UDFVALUE'] = table_udfvalue
            print(f'Таблица UDFVALUE сформирована')

            if 'UDFTYPE' in self.data3:
                table_udftype = self.data3['UDFTYPE'][
                    self.data3['UDFTYPE']['udf_type_id'].isin(table_udfvalue['udf_type_id'].tolist())
                    ]
                tables_dict['UDFTYPE'] = table_udftype
                print(f'Таблица UDFTYPE сформирована')

        # формирование таблицы PROJWBS
        print(f'Формирование таблицы PROJWBS')
        print(f'Список начальных идентификаторов wbs_id')
        wbs_ids = table_task['wbs_id'].to_list()
        print(wbs_ids)
        print(f'Список внутренних id - {wbs_ids}')
        print(f'Вызов функции get_wbs_with_parents')
        table_projwbs = self.get_wbs_with_parents(wbs_ids)
        tables_dict['PROJWBS'] = table_projwbs
        print(f'Таблица PROJWBS сформирована')

        # Формирование нового XERа:
        # таблицы идут в порядке исходного файла, заголовок ERMHDR берется из исходного файла
        ordered_tables = {name: tables_dict[name] for name in self.data3 if name in tables_dict}
        columns = {name: list(df.columns) for name, df in ordered_tables.items()}
        header = [self.data[0]] if self.data else None
        print('Xer сформирован')
        return XerFile(None, header, {}, ordered_tables, columns)

    def task(self, task_code):
        '''
        Возвращает объект класса Task

        Parameters
        ----------
        task_code : int
            task_id

        Returns
        -------
        task : объект класса Task

        '''
        df = self.data3['TASK']
        df = df[df['task_code']==task_code].squeeze()
        task = Task(task_code, df)
        return task

    def data_replace(self, data):
        """Заменяет строку в таблице TASK данными из Series (по task_id)."""
        df = self.data3['TASK']
        # Индекс TASK - целочисленный task_id, а в data task_id - строка,
        # поэтому ищем строку по колонке и не трогаем индекс таблицы
        matches = df.index[df['task_id'].astype(str) == str(data['task_id'])]
        if len(matches) == 0:
            print(f"Работа с task_id={data['task_id']} не найдена в таблице TASK")
            return
        df.loc[matches[0]] = data

    def data_import(self, data):

        for i in data.data.index:
            print(f'Обновление данных по работе {i}')
            task = self.task(i)
            task.data_update(data)
            #task.data[data_col] = df.at[i, import_col]
            self.data_replace(task.data)

    def close(self):
        """
        Закрывает текущий файл и очищает все данные.

        Process:
        - Сбрасывает file_path, columns в None
        - Очищает данные data, data2, data3

        Note:
            Должен вызываться перед открытием нового файла или закрытием приложения
        """
        self.file_path = None
        self.data = None
        self.data2 = None
        self.data3 = None
        self.columns = None

class Task:
    def __init__(self, task_code, data):
        self.task_code = task_code
        self.data = data
        
    def __repr__(self):
        return f'{self.task_code} - {self.data["task_name"]}'
    
    def predecessors(self, xer):
        return xer.predecessors(self.task_code)
    
    def data_update (self, data_for_update):
        
        if data_for_update.act_start:
            self.data['act_start_date'] = data_for_update.data.at[self.task_code, data_for_update.act_start]
        if data_for_update.act_end:
            self.data['act_end_date'] = data_for_update.data.at[self.task_code, data_for_update.act_end]

class DataImport:
    def __init__(self, data, act_start, act_end):
        self.data = data
        self.act_start = act_start
        self.act_end = act_end

def open_file(filepath: str) -> XerFile:
    table_list = []
    if filepath != "":
        print(filepath)
        with open(filepath, 'r', encoding='cp1251', errors = 'ignore') as f:
            lines = f.readlines()
            
        tables = {}
        tables_df = {}
        columns_order = {}
        current_table = None
        current_columns = None
        
        for line in lines:
            line = line.strip()

            if line.startswith('%T'):
                
                # Начало новой таблицы
                current_table = line.split('\t')[1]
                tables[current_table] = []
                # tables_df[current_table]=pd.DataFrame()
                columns_order[current_table] = []
            elif line.startswith('%F'):
                # Заголовки столбцов таблицы
                current_columns = line.split('\t')
                columns_order[current_table] = current_columns
            elif line.startswith('%R'):
                # Строка данных таблицы
                if current_table and current_columns:
                    row_data = line.split('\t')
                    row_dict = dict(zip(current_columns, row_data))
                    tables[current_table].append(row_dict)
                    
                    
                    
            elif line.startswith('%E'):
                pass
            
            
        for table_name, rows in tables.items():

            tables_df[table_name]=pd.DataFrame(rows)
            if table_name == 'TASK':
                tables_df[table_name].set_index('task_id', drop=False, inplace=True)
                tables_df[table_name].index.name = None
                tables_df[table_name].index = tables_df[table_name].index.astype(int)
            # Создаем DataFrame с нужным порядком столбцов
            # df = pd.DataFrame(rows)#, columns=columns)    
        
        table_list = sorted(tables)

    print (table_list)
    
    
    return XerFile(filepath, lines, tables, tables_df, columns_order)

def open_file_for_import (filepath: str, index, act_start=None, act_end=None):
    df = pd.read_excel(filepath, index_col=index)
    # 
    for i in [act_start, act_end]:
        if i:
            df[i] = pd.to_datetime(df[i]).dt.strftime('%d.%m.%Y')
    return DataImport(df, act_start, act_end)