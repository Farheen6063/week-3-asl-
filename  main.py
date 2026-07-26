import sqlite3
import os
import logging
from datetime import datetime, timedelta

# ==================== 1. LOGGER SETUP ====================
LOG_FILE = os.path.join(os.path.dirname(__file__), "..", "app.log")
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def log_info(message):
    logging.info(message)

def log_error(message):
    logging.error(message)


# ==================== 2. DATABASE SETUP ====================
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "library.db")

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Books Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        isbn TEXT UNIQUE NOT NULL,
        copies_available INTEGER NOT NULL CHECK(copies_available >= 0)
    );
    """)

    # 2. Members Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL
    );
    """)

    # 3. Loans Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS loans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER NOT NULL,
        member_id INTEGER NOT NULL,
        loan_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
        FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
    );
    """)

    # 4. Waiting List Table (FIFO)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS waiting_list (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER NOT NULL,
        member_id INTEGER NOT NULL,
        request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
        FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
    );
    """)

    conn.commit()
    conn.close()


# ==================== 3. REPOSITORY LAYER ====================
class LibraryRepository:

    def add_book(self, title, author, isbn, copies=1):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO books (title, author, isbn, copies_available) VALUES (?, ?, ?, ?)",
                    (title, author, isbn, copies)
                )
                conn.commit()
                log_info(f"Book added: {title} (ISBN: {isbn})")
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            log_error(f"Failed to add book: ISBN {isbn} already exists.")
            raise ValueError("A book with this ISBN already exists!")

    def get_all_books(self):
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM books")
            return [dict(row) for row in cursor.fetchall()]

    def add_member(self, name, email):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO members (name, email) VALUES (?, ?)",
                    (name, email)
                )
                conn.commit()
                log_info(f"Member added: {name} ({email})")
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            log_error(f"Failed to add member: Email {email} already exists.")
            raise ValueError("A member with this email already exists!")

    def get_all_members(self):
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM members")
            return [dict(row) for row in cursor.fetchall()]

    def borrow_book(self, member_id, book_id, loan_days=14):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            conn.execute("BEGIN TRANSACTION;")

            cursor.execute("SELECT copies_available FROM books WHERE id = ?", (book_id,))
            book = cursor.fetchone()
            if not book:
                raise ValueError("Book ID not found.")

            cursor.execute("SELECT id FROM members WHERE id = ?", (member_id,))
            member = cursor.fetchone()
            if not member:
                raise ValueError("Member ID not found.")

            if book['copies_available'] > 0:
                cursor.execute(
                    "UPDATE books SET copies_available = copies_available - 1 WHERE id = ?",
                    (book_id,)
                )
                loan_date = datetime.now().strftime("%Y-%m-%d")
                due_date = (datetime.now() + timedelta(days=loan_days)).strftime("%Y-%m-%d")
                cursor.execute(
                    "INSERT INTO loans (book_id, member_id, loan_date, due_date) VALUES (?, ?, ?, ?)",
                    (book_id, member_id, loan_date, due_date)
                )
                conn.commit()
                log_info(f"Member {member_id} successfully borrowed book {book_id}")
                return "Book borrowed successfully!"
            else:
                cursor.execute(
                    "INSERT INTO waiting_list (book_id, member_id) VALUES (?, ?)",
                    (book_id, member_id)
                )
                conn.commit()
                log_info(f"Member {member_id} added to waiting list for book {book_id}")
                return "No copies left! Member added to the FIFO waiting list."

        except Exception as e:
            conn.rollback()
            log_error(f"Borrow transaction failed: {e}")
            raise e
        finally:
            conn.close()

    def return_book(self, loan_id):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            conn.execute("BEGIN TRANSACTION;")

            cursor.execute("SELECT book_id, member_id FROM loans WHERE id = ?", (loan_id,))
            loan = cursor.fetchone()
            if not loan:
                raise ValueError("Loan record not found.")

            book_id = loan['book_id']

            cursor.execute("DELETE FROM loans WHERE id = ?", (loan_id,))

            cursor.execute(
                "SELECT id, member_id FROM waiting_list WHERE book_id = ? ORDER BY request_date ASC LIMIT 1",
                (book_id,)
            )
            next_in_line = cursor.fetchone()

            if next_in_line:
                wait_id = next_in_line['id']
                next_member_id = next_in_line['member_id']

                cursor.execute("DELETE FROM waiting_list WHERE id = ?", (wait_id,))
                
                loan_date = datetime.now().strftime("%Y-%m-%d")
                due_date = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
                cursor.execute(
                    "INSERT INTO loans (book_id, member_id, loan_date, due_date) VALUES (?, ?, ?, ?)",
                    (book_id, next_member_id, loan_date, due_date)
                )
                conn.commit()
                log_info(f"Book returned and reassigned to waiting member {next_member_id}")
                return "Book returned! Since someone was waiting, it was assigned to them automatically."
            else:
                cursor.execute(
                    "UPDATE books SET copies_available = copies_available + 1 WHERE id = ?",
                    (book_id,)
                )
                conn.commit()
                log_info(f"Book {book_id} returned to shelf.")
                return "Book returned successfully to stock!"

        except Exception as e:
            conn.rollback()
            log_error(f"Return transaction failed: {e}")
            raise e
        finally:
            conn.close()

    def get_active_loans_report(self):
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    loans.id AS loan_id,
                    members.name AS member_name,
                    members.email AS member_email,
                    books.title AS book_title,
                    books.isbn AS isbn,
                    loans.loan_date,
                    loans.due_date
                FROM loans
                JOIN members ON loans.member_id = members.id
                JOIN books ON loans.book_id = books.id;
            """)
            return [dict(row) for row in cursor.fetchall()]


# ==================== 4. MAIN MENU INTERFACE ====================
def main():
    init_db()
    repo = LibraryRepository()

    while True:
        print("\n==========================================")
        print("  LIBRARY MANAGEMENT SYSTEM (SQLite v3)  ")
        print("==========================================")
        print("1. Add New Book")
        print("2. View All Books")
        print("3. Add New Member")
        print("4. View All Members")
        print("5. Borrow Book")
        print("6. Return Book")
        print("7. View Active Loans Report (JOIN Query)")
        print("8. Exit")
        print("==========================================")

        choice = input("Select an option (1-8): ").strip()

        if choice == '1':
            title = input("Enter Book Title: ").strip()
            author = input("Enter Author: ").strip()
            isbn = input("Enter ISBN: ").strip()
            try:
                copies = int(input("Enter Number of Copies (Default 1): ") or "1")
                repo.add_book(title, author, isbn, copies)
                print("✓ Book added successfully!")
            except Exception as e:
                print(f"❌ Error: {e}")

        elif choice == '2':
            books = repo.get_all_books()
            print("\n--- ALL BOOKS ---")
            if not books:
                print("No books found.")
            for b in books:
                print(f"ID: {b['id']} | Title: {b['title']} | Author: {b['author']} | ISBN: {b['isbn']} | Available: {b['copies_available']}")

        elif choice == '3':
            name = input("Enter Member Name: ").strip()
            email = input("Enter Member Email: ").strip()
            try:
                repo.add_member(name, email)
                print("✓ Member registered successfully!")
            except Exception as e:
                print(f"❌ Error: {e}")

        elif choice == '4':
            members = repo.get_all_members()
            print("\n--- ALL MEMBERS ---")
            if not members:
                print("No members found.")
            for m in members:
                print(f"ID: {m['id']} | Name: {m['name']} | Email: {m['email']}")

        elif choice == '5':
            try:
                m_id = int(input("Enter Member ID: "))
                b_id = int(input("Enter Book ID: "))
                msg = repo.borrow_book(m_id, b_id)
                print(f"✓ Result: {msg}")
            except Exception as e:
                print(f"❌ Error: {e}")

        elif choice == '6':
            try:
                l_id = int(input("Enter Loan ID to Return: "))
                msg = repo.return_book(l_id)
                print(f"✓ Result: {msg}")
            except Exception as e:
                print(f"❌ Error: {e}")

        elif choice == '7':
            report = repo.get_active_loans_report()
            print("\n--- ACTIVE LOANS REPORT (JOIN QUERY) ---")
            if not report:
                print("No active loans.")
            for r in report:
                print(f"Loan ID: {r['loan_id']} | Member: {r['member_name']} | Book: {r['book_title']} | Loan Date: {r['loan_date']} | Due Date: {r['due_date']}")

        elif choice == '8':
            print("Exiting application. Goodbye!")
            break

        else:
            print("Invalid selection! Please enter a number from 1 to 8.")


if __name__ == "__main__":
    main()