import sqlite3
from datetime import datetime

class Database:
    def __init__(self, db_file="expenses.db"):
        self.conn = sqlite3.connect(db_file, check_same_thread=False)
        self.create_tables()
    
    def create_tables(self):
        """Create tables if they don't exist"""
        # Users table
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                name TEXT NOT NULL
            )
        """)
        
        # Expenses table (linked to users)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                description TEXT,
                date TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        
        # Budgets table
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                limit_amount REAL NOT NULL,
                UNIQUE(user_id, category),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        
        self.conn.commit()
    
    # User methods
    def create_user(self, email, password, name):
        try:
            self.conn.execute(
                "INSERT INTO users (email, password, name) VALUES (?, ?, ?)",
                (email, password, name)
            )
            self.conn.commit()
            return True, "User created"
        except sqlite3.IntegrityError:
            return False, "Email already exists"
    
    def get_user(self, email, password):
        cursor = self.conn.execute(
            "SELECT * FROM users WHERE email = ? AND password = ?",
            (email, password)
        )
        return cursor.fetchone()
    
    # Expense methods
    def add_expense(self, user_id, amount, category, description):
        date = datetime.now().isoformat()
        self.conn.execute(
            "INSERT INTO expenses (user_id, amount, category, description, date) VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, description, date)
        )
        self.conn.commit()
        return True
    
    def get_expenses(self, user_id):
     cursor = self.conn.execute(
        "SELECT id, user_id, amount, category, description, date FROM expenses WHERE user_id = ? ORDER BY date DESC",
        (user_id,)
     )
     return cursor.fetchall()
     
    def get_total_spent(self, user_id):
        cursor = self.conn.execute(
            "SELECT SUM(amount) FROM expenses WHERE user_id = ?",
            (user_id,)
        )
        result = cursor.fetchone()[0]
        return result or 0
    
    def get_summary_by_category(self, user_id):
        cursor = self.conn.execute(
            "SELECT category, SUM(amount) FROM expenses WHERE user_id = ? GROUP BY category",
            (user_id,)
        )
        return {row[0]: row[1] for row in cursor.fetchall()}
    
    def get_spent_in_category(self, user_id, category):
        cursor = self.conn.execute(
            "SELECT SUM(amount) FROM expenses WHERE user_id = ? AND category = ?",
            (user_id, category)
        )
        result = cursor.fetchone()[0]
        return result or 0
    
    # Budget methods
    def set_budget(self, user_id, category, limit_amount):
        try:
            self.conn.execute(
                "INSERT INTO budgets (user_id, category, limit_amount) VALUES (?, ?, ?)",
                (user_id, category, limit_amount)
            )
            self.conn.commit()
            return True, "Budget set"
        except sqlite3.IntegrityError:
            self.conn.execute(
                "UPDATE budgets SET limit_amount = ? WHERE user_id = ? AND category = ?",
                (limit_amount, user_id, category)
            )
            self.conn.commit()
            return True, "Budget updated"
    
    def get_budgets(self, user_id):
        cursor = self.conn.execute(
            "SELECT category, limit_amount FROM budgets WHERE user_id = ?",
            (user_id,)
        )
        return {row[0]: row[1] for row in cursor.fetchall()}