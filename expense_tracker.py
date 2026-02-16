from datetime import datetime
from database import Database

class Expense:
    def __init__(self, amount, category, description, date=None, exp_id=None):
        self.amount = amount
        self.category = category
        self.description = description
        self.date = date or datetime.now()
        self.id = exp_id or id(self)
    
    def get_info(self):
        if isinstance(self.date, datetime):
            date_str = self.date.strftime("%Y-%m-%d")
        else:
            date_str = str(self.date)[:10]
        return f"[{date_str}] {self.category}: ${self.amount} - {self.description}"


class ExpenseManager:
    def __init__(self, user_id, db=None):
        self.user_id = user_id
        self.db = db or Database()
    
    def add_expense(self, amount, category, description):
        self.db.add_expense(self.user_id, amount, category, description)
        
        # Check budget
        budgets = self.db.get_budgets(self.user_id)
        if category in budgets:
            spent = self.db.get_spent_in_category(self.user_id, category)
            limit = budgets[category]
            remaining = limit - spent
            
            if remaining < 0:
                return f"⚠️ OVER BUDGET! {category}: ${spent} / ${limit}"
            elif remaining < limit * 0.2:
                return f"⚠️ Low budget! {category}: ${spent} / ${limit}, ${remaining:.2f} left"
        
        return "Added successfully"
    
    def set_budget(self, category, limit):
        success, msg = self.db.set_budget(self.user_id, category, limit)
        return msg
    
    def get_all_expenses(self):
        rows = self.db.get_expenses(self.user_id)
        expenses = []
        for row in rows:
            # row: (id, user_id, amount, category, description, date)
            #  0    1        2       3          4          5
            exp = Expense(row[2], row[3], row[4], row[5], row[0])
            expenses.append(exp)
        return expenses
    
    def get_total_spent(self):
        return self.db.get_total_spent(self.user_id)
    
    def get_summary_by_category(self):
        return self.db.get_summary_by_category(self.user_id)
    
    def get_spent_in_category(self, category):
        return self.db.get_spent_in_category(self.user_id, category)
    
    @property
    def budgets(self):
        return self.db.get_budgets(self.user_id)