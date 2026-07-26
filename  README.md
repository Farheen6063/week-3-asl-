# Database-Backed Library Management System v3

**Track:** Software Development Track  
**Week:** Week 3 – Databases, SQL & Application Persistence  
**Repository Name:** asl-internship-swdev-week3-yourname  

---

## 📌 Project Overview
This project is an extension of the Library Management System (v3), migrating from JSON persistence to a fully structured, relational database powered by **SQLite v3**. The application isolates data persistence logic from business rules using the **Repository Design Pattern**, enforces relational integrity using foreign keys, handles concurrency with SQL transactions, and ensures safety against SQL Injection through parameterized queries.

---

## 🚀 Key Features & Implementation Details

1. **Relational Database Design & Schema Normalization:**
   - **`books`**: Stores book catalog with unique ISBN constraints and inventory tracking.
   - **`members`**: Stores registered library members with unique email constraints.
   - **`loans`**: Links members and books with automated `loan_date` and `due_date` management.
   - **`waiting_list`**: Implements a First-In-First-Out (FIFO) queue using timestamps for auto-reassigning books upon return.

2. **Data Integrity & Safety:**
   - **Foreign Keys**: Enforced via `PRAGMA foreign_keys = ON;` with `ON DELETE CASCADE` actions.
   - **Parameterized Queries**: All database inputs use `?` placeholders to mitigate SQL Injection risks.
   - **Transactions**: Multi-step operations (Borrow & Return) are wrapped inside atomic transactions (`BEGIN TRANSACTION`, `COMMIT`, `ROLLBACK`) to preserve data consistency.

3. **Repository Pattern Architecture:**
   - Business logic is strictly decoupled from database execution queries.

4. **Reporting & Logging:**
   - Uses relational **`JOIN`** queries to retrieve active loans combined with member and book metadata.
   - Logs application milestones and SQL exceptions gracefully to `app.log`.

---

## 📁 Repository Structure

```text
asl-internship-swdev-week3-yourname/
│
├── data/
│   └── library.db           # SQLite Relational Database (Auto-generated)
│
├── screenshots/             # Output Proofs
│   ├── main_menu.png
│   ├── add_book_member.png
│   ├── borrow_return.png
│   └── active_loans_report.png
│
├── src/                     # Modular Application Code
│   ├── database.py          # Database Connection & DDL Table Initialization
│   ├── logger.py            # Centralized Error & Info Logging
│   ├── repository.py        # Data Access Layer & Business Logic Rules
│   └── main.py              # CLI User Interface Loop
│
├── .gitignore               # Excludes database binaries, pycache, and log files
├── app.log                  # Execution and Error Log History
├── README.md                # Technical Documentation
└── requirements.txt         # Dependency Manifest

How to Run the Project

1. **Navigate to the Project Directory:**
   ```bash
   cd "week 3 asl" 
2 To run the application 
python src/main.py
database schema: 
books: id, title, author, isbn, available

members: id, name, email

loans: id, book_id, member_id, loan_date, due_date, return_date

waiting_list: id, book_id, member_id, created_at