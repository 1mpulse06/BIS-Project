
-- 0. Очистка старых таблиц для чистого развертывания
DROP TABLE IF EXISTS ums_logrecord CASCADE;
DROP TABLE IF EXISTS ums_message CASCADE;
DROP TABLE IF EXISTS ums_news CASCADE;
DROP TABLE IF EXISTS ums_request CASCADE;
DROP TABLE IF EXISTS ums_enrollment CASCADE;
DROP TABLE IF EXISTS ums_course_instructors CASCADE;
DROP TABLE IF EXISTS ums_course CASCADE;
DROP TABLE IF EXISTS ums_user CASCADE;

-- Также удаляем старые учебные таблицы, если остались
DROP TABLE IF EXISTS News, Student_Requests, Grades, Enrollments, Courses, Users, Roles, Departments CASCADE;

-- 1. Пользователи (ums_user)
CREATE TABLE ums_user (
    id SERIAL PRIMARY KEY,
    password VARCHAR(128) NOT NULL,
    last_login TIMESTAMP WITH TIME ZONE,
    is_superuser BOOLEAN NOT NULL DEFAULT FALSE,
    username VARCHAR(150) NOT NULL UNIQUE,
    first_name VARCHAR(150) NOT NULL DEFAULT '',
    last_name VARCHAR(150) NOT NULL DEFAULT '',
    email VARCHAR(254) NOT NULL DEFAULT '',
    is_staff BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    date_joined TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    role VARCHAR(10) NOT NULL DEFAULT 'STUDENT' CHECK (role IN ('ADMIN', 'MANAGER', 'TEACHER', 'STUDENT')),
    school VARCHAR(10) NOT NULL DEFAULT 'FIT' CHECK (school IN ('FIT', 'BS', 'SEOGI', 'ISE')),
    major VARCHAR(50) NOT NULL DEFAULT '',
    year_of_study SMALLINT CHECK (year_of_study >= 1 AND year_of_study <= 6),
    gpa NUMERIC(3, 2) CHECK (gpa >= 0.00 AND gpa <= 4.00),
    title VARCHAR(50) NOT NULL DEFAULT '',
    h_index SMALLINT NOT NULL DEFAULT 0 CHECK (h_index >= 0)
);

-- 2. Курсы (ums_course)
CREATE TABLE ums_course (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    credits SMALLINT NOT NULL DEFAULT 3 CHECK (credits > 0),
    target_major VARCHAR(50) NOT NULL DEFAULT 'Any',
    target_year SMALLINT NOT NULL DEFAULT 0 CHECK (target_year >= 0),
    capacity SMALLINT NOT NULL DEFAULT 30 CHECK (capacity > 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Преподаватели курсов — связь M:N (ums_course_instructors)
CREATE TABLE ums_course_instructors (
    id SERIAL PRIMARY KEY,
    course_id INT NOT NULL REFERENCES ums_course(id) ON DELETE CASCADE,
    user_id INT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    CONSTRAINT unique_course_instructor UNIQUE (course_id, user_id)
);

-- 4. Записи на курсы и оценки (ums_enrollment)
CREATE TABLE ums_enrollment (
    id SERIAL PRIMARY KEY,
    student_id INT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    course_id INT NOT NULL REFERENCES ums_course(id) ON DELETE CASCADE,
    attestation1 SMALLINT CHECK (attestation1 >= 0 AND attestation1 <= 30),
    attestation2 SMALLINT CHECK (attestation2 >= 0 AND attestation2 <= 30),
    final_exam SMALLINT CHECK (final_exam >= 0 AND final_exam <= 40),
    enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_student_course UNIQUE (student_id, course_id)
);

-- 5. Заявки студентов (ums_request)
CREATE TABLE ums_request (
    id SERIAL PRIMARY KEY,
    sender_id INT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    status VARCHAR(10) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_by_id INT REFERENCES ums_user(id) ON DELETE SET NULL
);

-- 6. Новости университета (ums_news)
CREATE TABLE ums_news (
    id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    author_id INT REFERENCES ums_user(id) ON DELETE SET NULL,
    is_published BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 7. Личные сообщения и уведомления (ums_message)
CREATE TABLE ums_message (
    id SERIAL PRIMARY KEY,
    sender_id INT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    receiver_id INT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    sent_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 8. Журнал действий / Аудит (ums_logrecord)
CREATE TABLE ums_logrecord (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES ums_user(id) ON DELETE SET NULL,
    action VARCHAR(255) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- БИЗНЕС-ЛОГИКА: Хранимая функция записи на курс
-- Проверяет: роль, лимит 21 кредит, < 3 завалов и наличие мест

CREATE OR REPLACE FUNCTION enroll_student_to_course(
    p_student_id INT,
    p_course_id INT
) 
RETURNS TEXT 
LANGUAGE plpgsql
AS $$
DECLARE
    v_role VARCHAR(10);
    v_capacity INT;
    v_enrolled_count INT;
    v_course_credits INT;
    v_course_name VARCHAR(100);
    v_current_credits INT;
    v_failed_count INT;
BEGIN
    -- 1. Проверка, что пользователь существует и является студентом
    SELECT role INTO v_role FROM ums_user WHERE id = p_student_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Пользователь с ID % не найден.', p_student_id;
    END IF;
    IF v_role <> 'STUDENT' THEN
        RAISE EXCEPTION 'Записать на курс можно только студента.';
    END IF;

    -- 2. Блокируем курс от одновременной записи и получаем данные
    SELECT name, credits, capacity 
    INTO v_course_name, v_course_credits, v_capacity
    FROM ums_course WHERE id = p_course_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Курс с ID % не найден.', p_course_id;
    END IF;

    -- 3. Проверка свободных мест
    SELECT COUNT(*) INTO v_enrolled_count FROM ums_enrollment WHERE course_id = p_course_id;
    IF v_enrolled_count >= v_capacity THEN
        RAISE EXCEPTION 'Отклонено: на курсе "%" нет свободных мест (%/%).', v_course_name, v_enrolled_count, v_capacity;
    END IF;

    -- 4. Проверка лимита 21 кредит
    SELECT COALESCE(SUM(c.credits), 0) INTO v_current_credits
    FROM ums_enrollment e
    JOIN ums_course c ON e.course_id = c.id
    WHERE e.student_id = p_student_id;

    IF v_current_credits + v_course_credits > 21 THEN
        RAISE EXCEPTION 'Отклонено: превышен лимит 21 кредит (сейчас %, курс добавит %).', v_current_credits, v_course_credits;
    END IF;

    -- 5. Проверка на 3 заваленных курса (final_exam IS NOT NULL и сумма < 50)
    SELECT COUNT(*) INTO v_failed_count
    FROM ums_enrollment
    WHERE student_id = p_student_id
      AND final_exam IS NOT NULL
      AND (COALESCE(attestation1, 0) + COALESCE(attestation2, 0) + final_exam) < 50;

    IF v_failed_count >= 3 THEN
        RAISE EXCEPTION 'Отклонено: у студента % заваленных курса (максимум 2).', v_failed_count;
    END IF;

    -- 6. Записываем студента и пишем в журнал действий
    INSERT INTO ums_enrollment (student_id, course_id) VALUES (p_student_id, p_course_id);
    
    INSERT INTO ums_logrecord (user_id, action)
    VALUES (p_student_id, 'Enrolled in course: ' || v_course_name);

    RETURN 'Успешно: студент зачислен на "' || v_course_name || '". Свободных мест осталось: ' || (v_capacity - v_enrolled_count - 1);
END;
$$;


-- ТЕСТОВЫЕ ДАННЫЕ (Seed Data)

INSERT INTO ums_user (username, first_name, last_name, email, password, role, school, major, year_of_study, gpa, is_staff, is_superuser) VALUES
('admin', 'System', 'Admin', 'admin@kbtu.kz', 'pbkdf2_sha256$dummy1', 'ADMIN', 'FIT', '', NULL, NULL, TRUE, TRUE),
('manager', 'Aida', 'Manager', 'manager@kbtu.kz', 'pbkdf2_sha256$dummy2', 'MANAGER', 'FIT', '', NULL, NULL, TRUE, FALSE),
('dr_smith', 'John', 'Smith', 'j.smith@kbtu.kz', 'pbkdf2_sha256$dummy3', 'TEACHER', 'FIT', '', NULL, NULL, FALSE, FALSE),
('alikhan', 'Alikhan', 'Nurlanov', 'a_nurlanov@kbtu.kz', 'pbkdf2_sha256$dummy4', 'STUDENT', 'FIT', 'Information Systems', 2, 3.65, FALSE, FALSE);

INSERT INTO ums_course (name, credits, target_major, target_year, capacity) VALUES
('Database Management Systems', 4, 'Information Systems', 2, 25),
('Algorithms and Data Structures', 4, 'Information Systems', 2, 1),
('Principles of Management', 3, 'Business', 1, 30);

INSERT INTO ums_course_instructors (course_id, user_id) VALUES (1, 3), (2, 3);

INSERT INTO ums_enrollment (student_id, course_id, attestation1, attestation2, final_exam) VALUES
(4, 1, 28, 27, 38); -- Итого 93 балла (сдан)

INSERT INTO ums_request (sender_id, content, status, reviewed_by_id) VALUES
(4, 'Прошу выдать официальный транскрипт для стажировки.', 'APPROVED', 2);

INSERT INTO ums_message (sender_id, receiver_id, text) VALUES
(2, 4, 'Ваша заявка на транскрипт одобрена. Можете забрать в деканате.');

INSERT INTO ums_news (title, content, author_id, is_published) VALUES
('Открыта регистрация на осенний семестр', 'Максимальный лимит — 21 кредит на студента.', 1, TRUE);

INSERT INTO ums_logrecord (user_id, action) VALUES
(4, 'Student logged in and checked grades.');


-- 1. Функция-триггер при изменении статуса заявки студента
CREATE OR REPLACE FUNCTION fn_on_request_status_update()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_status_text TEXT;
BEGIN
    IF OLD.status IS DISTINCT FROM NEW.status AND NEW.status IN ('APPROVED', 'REJECTED') THEN
        IF NEW.status = 'APPROVED' THEN
            v_status_text := 'одобрена';
        ELSE
            v_status_text := 'отклонена';
        END IF;

        -- Автоматически отправляем уведомление студенту в ums_message
        IF NEW.reviewed_by_id IS NOT NULL THEN
            INSERT INTO ums_message (sender_id, receiver_id, text)
            VALUES (
                NEW.reviewed_by_id,
                NEW.sender_id,
                'Статус вашей заявки ("' || LEFT(NEW.content, 40) || '...") изменён: ' || v_status_text || '.'
            );
        END IF;

        -- Автоматически пишем в журнал аудита ums_logrecord
        INSERT INTO ums_logrecord (user_id, action)
        VALUES (
            NEW.reviewed_by_id,
            'Request #' || NEW.id || ' status changed to ' || NEW.status
        );
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_request_status_change ON ums_request;
CREATE TRIGGER trg_request_status_change
AFTER UPDATE ON ums_request
FOR EACH ROW
EXECUTE FUNCTION fn_on_request_status_update();

-- 2. Функция-триггер при публикации новости
CREATE OR REPLACE FUNCTION fn_on_news_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO ums_logrecord (user_id, action)
    VALUES (NEW.author_id, 'Published news: ' || LEFT(NEW.title, 100));
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_news_created ON ums_news;
CREATE TRIGGER trg_news_created
AFTER INSERT ON ums_news
FOR EACH ROW
EXECUTE FUNCTION fn_on_news_insert();



CREATE TABLE IF NOT EXISTS ums_user_groups (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    group_id INTEGER NOT NULL REFERENCES auth_group(id) ON DELETE CASCADE,
    UNIQUE (user_id, group_id)
);

CREATE TABLE IF NOT EXISTS ums_user_user_permissions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES ums_user(id) ON DELETE CASCADE,
    permission_id INTEGER NOT NULL REFERENCES auth_permission(id) ON DELETE CASCADE,
    UNIQUE (user_id, permission_id)
);
