def save_xer_d3(self, selected_tables: list = None) -> bool:
    '''
    Сохранение xer файла.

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