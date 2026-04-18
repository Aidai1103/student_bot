import sqlite3

def init_db():
    conn = sqlite3.connect('students.db')
    cursor = conn.cursor()

   
    cursor.execute('DROP TABLE IF EXISTS faq')
    cursor.execute('DROP TABLE IF EXISTS schedule')
    cursor.execute('DROP TABLE IF EXISTS quiz')

    cursor.execute('CREATE TABLE faq (question TEXT, answer TEXT)')
    cursor.execute('CREATE TABLE schedule (day TEXT, lesson TEXT, time TEXT)')
    cursor.execute('CREATE TABLE quiz (question TEXT, option1 TEXT, option2 TEXT, option3 TEXT, correct_idx INTEGER)')

    schedule_data = [
        ('Понедельник', 'Корейский язык', '11:30'),
        ('Понедельник', 'Компьютерно-Инженерная графика', '13:00'),
        ('Понедельник', 'КПВ-Инфотех', '14:30'),
        ('Вторник', 'Корейский язык', '11:30'),
        ('Вторник', 'История Кореи', '13:00'),
        ('Вторник', 'Прикладное Востоковедение', '14:30'),
        ('Среда', 'Корейский язык', '11:30'),
        ('Среда', 'Прикладное Востоковедение', '13:00'),
        ('Четверг', 'Корейский язык', '11:30'),
        ('Четверг', 'КПВ-Инфотех', '13:00'),
        ('Четверг', 'Компьютерно-Инженерная графика', '14:30'),
        ('Четверг', 'Сети и системы передачи информации', '16:00'),
        ('Пятница', 'Корейский язык', '11:30'),
        ('Пятница', 'Объектно-ориентированное программирование', '13:00')
    ]
    cursor.executemany('INSERT INTO schedule VALUES (?, ?, ?)', schedule_data)

    faq_data = [
        ('Где найти расписание сессии?', 'Оно обычно публикуется на сайте вуза за 2 недели до начала.'),
        ('Как сбросить пароль от учебной почты?', 'Обратитесь в IT-отдел в главном корпусе.'),
        ('Что такое ООП?', 'Это Объектно-ориентированное программирование — парадигма, которую вы учите в пятницу.')
    ]
    cursor.executemany('INSERT INTO faq VALUES (?, ?)', faq_data)

    quiz_data = [
        ('Что означает аббревиатура SQL?', 'Structured Query Language', 'Simple Queue Logic', 'System Quick Link', 1),
        ('Какой язык программирования считается основным для Data Science?', 'C++', 'Python', 'PHP', 2),
        ('Как называется процесс поиска и исправления ошибок в коде?', 'Логирование', 'Компиляция', 'Отладка (Debugging)', 3),
        ('Что из этого является "мозгом" компьютера?', 'Оперативная память', 'Процессор (CPU)', 'Жесткий диск', 2),
        ('Для чего используется система Git?', 'Для создания сайтов', 'Для управления версиями кода', 'Для очистки кэша', 2),
        ('Что такое "Frontend" разработка?', 'Работа с базой данных', 'Создание серверной логики', 'Разработка внешней части сайта', 3)
    ]
    cursor.executemany('INSERT INTO quiz VALUES (?, ?, ?, ?, ?)', quiz_data)

    conn.commit()
    conn.close()
    print("✅ База данных успешно ПЕРЕСОЗДАНА. IT-викторина готова!")

if __name__ == "__main__":
    init_db()