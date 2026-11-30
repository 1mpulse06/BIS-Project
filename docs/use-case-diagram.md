# Use-case diagram

4 actors, 11 use cases.

![Use-case diagram](diagrams/use-case.png)

Same diagram as Mermaid code:

```mermaid
flowchart LR
    Student(["👤 Student"])
    Teacher(["👤 Teacher"])
    Manager(["👤 Manager"])
    Admin(["👤 Admin"])

    subgraph UMS["University Management System"]
        UC1(["Log in"])
        UC2(["Register for courses"])
        UC3(["View schedule and grades"])
        UC4(["Borrow a library book"])
        UC5(["Send a request"])
        UC6(["Enter grades and attendance"])
        UC7(["Review requests"])
        UC8(["Manage courses and enrollments"])
        UC9(["View dashboard and analytics"])
        UC10(["Manage users and roles"])
        UC11(["Block user / reset password"])
    end

    Student --- UC1
    Student --- UC2
    Student --- UC3
    Student --- UC4
    Student --- UC5
    Teacher --- UC1
    Teacher --- UC3
    Teacher --- UC6
    Manager --- UC1
    Manager --- UC7
    Manager --- UC8
    Manager --- UC9
    Admin --- UC1
    Admin --- UC9
    Admin --- UC10
    Admin --- UC11
```

| Actor | Use cases |
|---|---|
| Student | log in, register for courses, view schedule and grades, borrow a book, send a request |
| Teacher | log in, view schedule, enter grades and attendance |
| Manager | log in, review requests, manage courses and enrollments, view dashboard and analytics |
| Admin | everything a manager can do, plus manage users and roles, block users, reset passwords |
