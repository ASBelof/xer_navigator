# -*- coding: utf-8 -*-
"""
Created on Fri Nov 27 12:35:47 2026

@author: User
"""

path = "D:\wking\ИКСГ\\кураэс\\2026.11\\nov\\KUR34.ITS.U3-BP_v1_доработан000.xer"

# projectwbs.to_csv(r'D:/wking/ИКСГ/RUP/2023.02/projectwbs.xer', index=False, sep='\t')

lists = {'CALENDAR' : xer.data3['CALENDAR'],
         'SCHEDOPTIONS' : xer.data3['SCHEDOPTIONS'],
         'OBS' : xer.data3['OBS'],
         'PROJECT' : xer.data3['PROJECT'],
         'PROJWBS' : xer.data3['PROJWBS'],
         'TASK' : xer.data3['TASK'],
         'TASKPRED' : xer.data3['TASKPRED'],
         'UDFTYPE' : xer.data3['UDFTYPE'],
         'UDFVALUE' : xer.data3['UDFVALUE']
         }

with open (path, 'w', encoding='cp1251', newline='\n') as f:
    f.write(F'ERMHDR\t18.8\t{upd_date}\tProject\tBelov\tAlexander Belov\tdbxDatabaseNoName\tProject Management\tRUB\n')

for i, l in lists.items():
    with open (path, 'a', encoding='cp1251', newline='\n') as f:
        f.write(f'%T\t{i}\n')
        # l.insert(loc=0, column='%F', value='%R')
        df_string = l.to_csv(index=False, sep='\t')
        f.write(df_string)
with open (path, 'a', encoding='cp1251', newline='\n') as f:
    f.write('%E')
    
    
    
def save_xer_d3(xer, selected_tables: list = None):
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
    if not xer:
        print('Ошибка! XER-файл не выбран!')
        return False



    file_path = "D:\wking\ИКСГ\кураэс\\2026.11\\nov\\KUR34.ITS.U3-BP_v1_доработан.xer"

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
            selected_tables = xer.tables()

        # запись первой строки
        if xer.data:
            pd.read_csv(StringIO(xer.data[0])).to_csv(
                path_to_new_xer,
                encoding='cp1251',
                index=False,
                mode='a',
                lineterminator='\n'
            )

        # запись основных данных
        for table_name, df in xer.data3.items():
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