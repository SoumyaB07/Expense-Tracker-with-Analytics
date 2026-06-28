"""
Expense Tracker with Analytics
Author: Soumya Bhanushali
Description: A CLI-based personal finance tracker using SQLite
Concepts: DBMS, SQL queries, Data aggregation, Financial analysis
"""

import sqlite3
import csv
import os
from datetime import datetime, date
from collections import defaultdict

# ─────────────────────────────────────────────
# Database Setup
# ─────────────────────────────────────────────

DB_NAME = "expenses.db"

def connect():
    """Connect to SQLite database."""
    return sqlite3.connect(DB_NAME)

def initialize_db():
    """
    Create tables if they don't exist.
    Schema Design (Normalized):
      - categories: lookup table for expense categories
      - expenses: main transaction table
    """
    conn = connect()
    cursor = conn.cursor()

    # Categories table (1NF, 2NF, 3NF compliant)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT NOT NULL UNIQUE
        )
    """)

    # Expenses table with FK constraint
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT NOT NULL,
            amount      REAL NOT NULL CHECK(amount > 0),
            category_id INTEGER NOT NULL,
            description TEXT,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    # Seed default categories
    default_categories = ["Food", "Transport", "Education", "Entertainment",
                          "Health", "Shopping", "Utilities", "Other"]
    for cat in default_categories:
        cursor.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (cat,))

    conn.commit()
    conn.close()
    print("  ✔ Database initialized: expenses.db\n")

# ─────────────────────────────────────────────
# Core CRUD Operations
# ─────────────────────────────────────────────

def add_expense(amount: float, category: str, description: str = "", expense_date: str = None):
    """
    INSERT a new expense record.
    SQL: INSERT INTO expenses (date, amount, category_id, description)
    """
    if expense_date is None:
        expense_date = date.today().isoformat()

    conn = connect()
    cursor = conn.cursor()

    # Get or create category
    cursor.execute("SELECT id FROM categories WHERE name = ?", (category,))
    row = cursor.fetchone()
    if row is None:
        cursor.execute("INSERT INTO categories (name) VALUES (?)", (category,))
        category_id = cursor.lastrowid
    else:
        category_id = row[0]

    cursor.execute("""
        INSERT INTO expenses (date, amount, category_id, description)
        VALUES (?, ?, ?, ?)
    """, (expense_date, amount, category_id, description))

    conn.commit()
    conn.close()
    print(f"  ✔ Added: ₹{amount:.2f} under '{category}' on {expense_date}")

def view_all_expenses():
    """
    SELECT all expenses with JOIN on categories.
    SQL: SELECT e.*, c.name FROM expenses e JOIN categories c ON e.category_id = c.id
    """
    conn = connect()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.id, e.date, e.amount, c.name, e.description
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        ORDER BY e.date DESC
    """)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        print("\n  No expenses recorded yet.\n")
        return

    print(f"\n  {'ID':<5} {'Date':<12} {'Amount':>10} {'Category':<15} {'Description'}")
    print("  " + "─" * 60)
    for row in rows:
        desc = row[4] if row[4] else "-"
        print(f"  {row[0]:<5} {row[1]:<12} ₹{row[2]:>8.2f} {row[3]:<15} {desc}")
    print()

def delete_expense(expense_id: int):
    """DELETE an expense by ID."""
    conn = connect()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    if cursor.rowcount == 0:
        print(f"  [!] No expense with ID {expense_id}")
    else:
        print(f"  ✔ Deleted expense #{expense_id}")
    conn.commit()
    conn.close()

# ─────────────────────────────────────────────
# Analytics (Aggregation Queries)
# ─────────────────────────────────────────────

def monthly_summary():
    """
    GROUP BY month to show spending trends.
    SQL: SELECT strftime('%Y-%m'), SUM(amount), COUNT(*) GROUP BY month
    """
    conn = connect()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT strftime('%Y-%m', date) AS month,
               SUM(amount)            AS total,
               COUNT(*)               AS transactions
        FROM expenses
        GROUP BY month
        ORDER BY month DESC
    """)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        print("\n  No data available.\n")
        return

    print(f"\n  {'Month':<12} {'Total Spent':>12} {'Transactions':>14}")
    print("  " + "─" * 42)
    for row in rows:
        print(f"  {row[0]:<12} ₹{row[1]:>10.2f} {row[2]:>14}")
    print()

def category_breakdown(month: str = None):
    """
    Category-wise spending using GROUP BY + JOIN.
    Optional filter: a specific month like '2026-06'
    """
    conn = connect()
    cursor = conn.cursor()

    if month:
        cursor.execute("""
            SELECT c.name, SUM(e.amount) AS total, COUNT(*) AS count
            FROM expenses e
            JOIN categories c ON e.category_id = c.id
            WHERE strftime('%Y-%m', e.date) = ?
            GROUP BY c.name
            ORDER BY total DESC
        """, (month,))
        label = f"for {month}"
    else:
        cursor.execute("""
            SELECT c.name, SUM(e.amount) AS total, COUNT(*) AS count
            FROM expenses e
            JOIN categories c ON e.category_id = c.id
            GROUP BY c.name
            ORDER BY total DESC
        """)
        label = "(all time)"

    rows = cursor.fetchall()
    conn.close()

    if not rows:
        print(f"\n  No data {label}.\n")
        return

    grand_total = sum(r[1] for r in rows)
    print(f"\n  Category Breakdown {label}:")
    print(f"  {'Category':<15} {'Amount':>10} {'%':>7} {'Txns':>6}")
    print("  " + "─" * 42)
    for row in rows:
        pct = (row[1] / grand_total * 100) if grand_total else 0
        bar = "█" * int(pct / 5)
        print(f"  {row[0]:<15} ₹{row[1]:>8.2f} {pct:>6.1f}% {row[2]:>4}  {bar}")
    print(f"\n  Total: ₹{grand_total:.2f}\n")

def top_spending_days(n: int = 5):
    """Find the top N highest spending days."""
    conn = connect()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT date, SUM(amount) AS total
        FROM expenses
        GROUP BY date
        ORDER BY total DESC
        LIMIT ?
    """, (n,))
    rows = cursor.fetchall()
    conn.close()

    print(f"\n  Top {n} Spending Days:")
    print("  " + "─" * 30)
    for i, row in enumerate(rows, 1):
        print(f"  #{i} {row[0]}  →  ₹{row[1]:.2f}")
    print()

# ─────────────────────────────────────────────
# Export to CSV
# ─────────────────────────────────────────────

def export_csv(filename: str = "expenses_export.csv"):
    """Export all expenses to a CSV file."""
    conn = connect()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.id, e.date, e.amount, c.name, e.description
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        ORDER BY e.date
    """)
    rows = cursor.fetchall()
    conn.close()

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "Date", "Amount", "Category", "Description"])
        writer.writerows(rows)

    print(f"  ✔ Exported {len(rows)} records to '{filename}'\n")

# ─────────────────────────────────────────────
# CLI Menu
# ─────────────────────────────────────────────

def show_menu():
    print("╔══════════════════════════════════════╗")
    print("║    💰 Expense Tracker & Analytics    ║")
    print("╠══════════════════════════════════════╣")
    print("║  1. Add Expense                      ║")
    print("║  2. View All Expenses                ║")
    print("║  3. Delete Expense                   ║")
    print("║  4. Monthly Summary                  ║")
    print("║  5. Category Breakdown               ║")
    print("║  6. Top Spending Days                ║")
    print("║  7. Export to CSV                    ║")
    print("║  0. Exit                             ║")
    print("╚══════════════════════════════════════╝")

def get_categories():
    conn = connect()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM categories ORDER BY name")
    cats = [r[0] for r in cursor.fetchall()]
    conn.close()
    return cats

def main():
    initialize_db()
    show_menu()

    while True:
        choice = input("\n  Enter choice: ").strip()

        if choice == "1":
            try:
                amount = float(input("  Amount (₹): "))
                cats = get_categories()
                print(f"  Categories: {', '.join(cats)}")
                category = input("  Category: ").strip().title()
                description = input("  Description (optional): ").strip()
                date_input = input("  Date (YYYY-MM-DD, blank=today): ").strip()
                add_expense(amount, category, description, date_input or None)
            except ValueError:
                print("  [!] Invalid amount.")

        elif choice == "2":
            view_all_expenses()

        elif choice == "3":
            view_all_expenses()
            try:
                eid = int(input("  Enter expense ID to delete: "))
                delete_expense(eid)
            except ValueError:
                print("  [!] Invalid ID.")

        elif choice == "4":
            monthly_summary()

        elif choice == "5":
            month = input("  Filter by month? (YYYY-MM, blank=all): ").strip()
            category_breakdown(month or None)

        elif choice == "6":
            top_spending_days()

        elif choice == "7":
            export_csv()

        elif choice == "0":
            print("\n  Goodbye! Keep tracking your expenses. 💪\n")
            break

        else:
            print("  [!] Invalid option. Try again.")

if __name__ == "__main__":
    main()
