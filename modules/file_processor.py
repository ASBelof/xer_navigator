import os
import pandas as pd
from pandas.io.excel import ExcelWriter
from io import StringIO
from typing import Union, List
# from PySide6.QtWidgets import QFileDialog

pd.set_option('display.max_rows', 100)

# добавить функцию по формированию xer файла по списку работ
# добавить функцию по формированию excel из xer файла
# добавить функцию проверки циклов (петель)
# добавить функцию возврата списка последователей
# создание других классов TASK, PROJWBS для работы непосредственно с таблицами
# добавить функцию для актуализации дат по работам


class XerFile:
    file_path = ''
    def __init__(self, file_path, data, data2, data3, columns):
        self.file_path = file_path
        self.data = data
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
        Возвращает данные конкретной таблицы.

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

    def predecessors(self, id) -> list:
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

    def successors (self, id) -> list:
        '''
        Возвращает список последователей по task_id работы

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

    def find_loops (self):
        """Функция для проверки наличия петель в прокте.
    
        В случае наличия петель, расчет расписания невозможен.
        Бывает, что при расчете расписания перечень петель не выводится ни на экран, ни в лог.
        Данная функция позволяет выявить все петли.
        
        Используется библиотека networkx
        """
        import networkx as nx
        DG = nx.DiGraph()
        df = self.data3['TASKPRED']
        df_task = self.data3['TASK']
        edge_list = list(zip(df['pred_task_id'].astype(int), df['task_id'].astype(int))) #здесь формируется список кортежей
        
        DG.add_edges_from(edge_list)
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
        print('Открываю эксельку со списком id')
        spl_tasks_list = pd.read_excel(file_path, header=None)
        print('Превращаю её в список')
        task_list = spl_tasks_list[0].values.tolist()
        print(f'Кол-во идентификаторов в списке - {len(task_list)}шт.')

        list_of_tables = ['PROJECT', 'CALENDAR', 'TASK', 'PROJWBS', 'UDFTYPE', 'UDFVALUE', 'TASKPRED']

        # создание пустого словаря для дальнейшего внесения в него таблиц
        tables_dict = {}
        
        # копирование в словарь таблиц, которые не меняются
        tables_dict['PROJECT'] = self.data3['PROJECT']
        tables_dict['CALENDAR'] = self.data3['CALENDAR']
        print(f'Таблицы PROJECT и CALENDAR скопированы')

        # формирование таблицы TASK
        table_task = self.data3['TASK'][
            self.data3['TASK']['task_code'].isin(task_list)
            ]
        tables_dict['TASK'] = table_task
        print(f'Таблица TASK сформирована')

        # формирование таблицы TASKPRED
        task_ids = table_task['task_id'].tolist()
        
        table_taskpred = self.data3['TASKPRED'][
            (self.data3['TASKPRED']['task_id'].isin(task_ids)) &
            (self.data3['TASKPRED']['pred_task_id'].isin(task_ids))
            ]
        tables_dict['TASKPRED'] = table_taskpred
        print(f'Таблица TASKPRED сформирована')

        # формирование таблицы UDFVALUE
        table_udfvalue = self.data3['UDFVALUE'][
            self.data3['UDFVALUE']['fk_id'].isin(task_ids)
            ]
        tables_dict['UDFVALUE'] = table_udfvalue
        print(f'Таблица UDFVALUE сформирована')

        # формирование таблицы UDFTYPE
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

        # Формирование нового XERа
        print('Возврат функции extract')
        return XerFile(None, None, None, tables_dict, None)
        print('Xer сформирован')

    def task(self, task_code):
        '''
        Возвращает объект класса Task

        Parameters
        ----------
        task_code : TYPE
            DESCRIPTION.

        Returns
        -------
        task : TYPE
            DESCRIPTION.

        '''
        df = self.data3['TASK']
        df = df[df['task_code']==task_code].squeeze()
        task = Task(task_code, df)
        return task

    def data_replace(self, data):
        self.data3['TASK'].set_index('task_id', drop=False, inplace=True)
        self.data3['TASK'].loc[data['task_id']] = data
        self.data3['TASK'].reset_index(inplace=True, drop=True)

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