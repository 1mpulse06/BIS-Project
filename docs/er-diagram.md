# ER diagram

![ER diagram](diagrams/er-diagram.png)

10 entities (plus the course–teacher link table) with primary and foreign keys, based on the models in
[admin-panel/ums/models.py](../admin-panel/ums/models.py).

```mermaid
erDiagram
    USER ||--o{ ENROLLMENT : "student"
    COURSE ||--o{ ENROLLMENT : "has"
    USER }o--o{ COURSE : "teaches (instructors)"
    COURSE ||--o{ SESSION : "has"
    SESSION ||--o{ ATTENDANCE : "has"
    USER ||--o{ ATTENDANCE : "student"
    USER ||--o{ REQUEST : "sends"
    USER ||--o{ MESSAGE : "sends / receives"
    USER ||--o{ LIBRARY_LOAN : "borrows"
    LIBRARY_BOOK ||--o{ LIBRARY_LOAN : "is borrowed"
    USER ||--o{ LOG_RECORD : "does"

    USER {
        int id PK
        string username
        string role
        string school
        string major
        int year_of_study
        decimal gpa
    }
    COURSE {
        int id PK
        string name
        string code
        int credits
        int capacity
    }
    ENROLLMENT {
        int id PK
        int student_id FK
        int course_id FK
        int attestation1
        int attestation2
        int final_exam
    }
    SESSION {
        int id PK
        int course_id FK
        int day_of_week
        time start_time
        string room
    }
    ATTENDANCE {
        int id PK
        int student_id FK
        int session_id FK
        date date
        string status
    }
    REQUEST {
        int id PK
        int sender_id FK
        int reviewed_by_id FK
        string status
    }
    MESSAGE {
        int id PK
        int sender_id FK
        int receiver_id FK
        string text
    }
    LIBRARY_BOOK {
        int id PK
        string title
        string isbn
        int copies
    }
    LIBRARY_LOAN {
        int id PK
        int book_id FK
        int user_id FK
        date due_at
        date returned_at
    }
    LOG_RECORD {
        int id PK
        int user_id FK
        string action
        datetime timestamp
    }
```

Main rules: one student cannot be enrolled in the same course twice (`unique (student, course)`),
one attendance mark per student, class and date (`unique (student, session, date)`).
