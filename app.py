import streamlit as st
import hashlib
from expense_tracker import ExpenseManager, Expense
from database import Database
from rag_assistant import ExpenseRAG

# Initialize database
db = Database()

# Page config
st.set_page_config(page_title="Expense Tracker", page_icon="💰", layout="wide")

# Session state for login
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None
    st.session_state.manager = None

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# Login/Register UI
if not st.session_state.logged_in:
    st.title("💰 Expense Tracker - Login")
    
    tab1, tab2 = st.tabs(["Login", "Register"])
    
    with tab1:
        st.subheader("Existing User")
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_pass")
        
        if st.button("Login"):
            user = db.get_user(email, hash_password(password))
            if user:
                st.session_state.logged_in = True
                st.session_state.user = user
                st.session_state.manager = ExpenseManager(user[0], db)
                st.success(f"Welcome {user[3]}!")
                st.rerun()
            else:
                st.error("Invalid email or password")
    
    with tab2:
        st.subheader("New User")
        name = st.text_input("Name", key="reg_name")
        email = st.text_input("Email", key="reg_email")
        password = st.text_input("Password", type="password", key="reg_pass")
        
        if st.button("Register"):
            success, msg = db.create_user(email, hash_password(password), name)
            if success:
                st.success("Account created! Please login.")
            else:
                st.error(msg)

else:
    # MAIN APP (Logged in)
    user = st.session_state.user
    manager = st.session_state.manager
    
    st.title(f"💰 Welcome, {user[3]}!")
    
    col1, col2 = st.columns([1, 3])
    
    with col1:
        st.subheader("➕ Add Expense")
        with st.form("expense_form"):
            amount = st.number_input("Amount ($)", min_value=0.01, value=10.0, step=0.5)
            category = st.selectbox("Category", ["Food", "Transport", "Bills", "Entertainment", "Shopping", "Other"])
            description = st.text_input("Description")
            
            if st.form_submit_button("Add"):
                result = manager.add_expense(amount, category, description)
                if "⚠️" in result:
                    st.warning(result)
                else:
                    st.success(result)
                st.rerun()
        
        st.subheader("🎯 Set Budget")
        with st.form("budget_form"):
            budget_cat = st.selectbox("Budget Category", ["Food", "Transport", "Bills", "Entertainment", "Shopping", "Other"], key="bud_cat")
            budget_limit = st.number_input("Limit ($)", min_value=1.0, value=100.0, step=10.0)
            
            if st.form_submit_button("Set Budget"):
                result = manager.set_budget(budget_cat, budget_limit)
                st.success(result)
                st.rerun()
        
        if st.button("🚪 Logout"):
            st.session_state.logged_in = False
            st.session_state.user = None
            st.session_state.manager = None
            st.rerun()
    
    with col2:
        # Dashboard
        st.subheader("📊 Dashboard")
        
        # FIXED: Use get_all_expenses() instead of .expenses
        all_expenses = manager.get_all_expenses()
        
        met1, met2, met3 = st.columns(3)
        with met1:
            st.metric("Total Spent", f"${manager.get_total_spent():.2f}")
        with met2:
            st.metric("Number of Expenses", len(all_expenses))  # ✅ FIXED
        with met3:
            st.metric("Budgets", len(manager.budgets))
        
        # Recent expenses
        st.subheader("📝 Recent Expenses")
        
        if not all_expenses:
            st.info("No expenses yet!")
        else:
            for exp in all_expenses[:10]:
                st.text(exp.get_info())
        
        # Charts
        st.subheader("📈 Analysis")
        categories = manager.get_summary_by_category()
        
        if categories:
            col1, col2 = st.columns(2)
            
            with col1:
                import matplotlib.pyplot as plt
                fig, ax = plt.subplots()
                ax.bar(categories.keys(), categories.values(), color='skyblue')
                ax.set_ylabel("Amount ($)")
                plt.xticks(rotation=45)
                st.pyplot(fig)
            
            with col2:
                fig, ax = plt.subplots()
                ax.pie(categories.values(), labels=categories.keys(), autopct='%1.1f%%')
                st.pyplot(fig)
        
        # Budget status
        if manager.budgets:
            st.subheader("🎯 Budget Status")
            for cat, limit in manager.budgets.items():
                spent = manager.get_spent_in_category(cat)
                pct = (spent / limit * 100) if limit > 0 else 0
                
                col1, col2, col3 = st.columns([1, 2, 1])
                with col1:
                    st.text(cat)
                with col2:
                    st.progress(min(pct / 100, 1.0))
                    st.caption(f"${spent:.2f} / ${limit:.2f}")
                with col3:
                    if pct > 100:
                        st.error(f"{pct:.0f}%")
                    elif pct > 80:
                        st.warning(f"{pct:.0f}%")
                    else:
                        st.success(f"{pct:.0f}%")

from rag_assistant import ExpenseRAG

# Initialize RAG (only when needed to save memory)
if 'rag' not in st.session_state:
    st.session_state.rag = None

# AI Assistant Tab
st.header("🤖 AI Financial Assistant (Powered by Ollama)")

# Check Ollama status
col1, col2 = st.columns([3, 1])
with col1:
    user_question = st.text_input(
        "Ask anything about your finances:",
        placeholder="Why did I spend so much on food last month?"
    )

with col2:
    if st.button("🔄 Refresh AI Data"):
        if st.session_state.rag:
            st.session_state.rag.refresh_data()
            st.success("Data refreshed!")

# Initialize RAG button
if st.session_state.rag is None:
    if st.button("🚀 Start AI Assistant"):
        with st.spinner("Loading AI model... (this may take a minute)"):
            try:
                st.session_state.rag = ExpenseRAG()
                st.success("AI Assistant ready!")
            except Exception as e:
                st.error(f"Failed to start AI. Is Ollama running? Error: {e}")

# Ask question
if user_question and st.session_state.rag:
    with st.spinner("AI is analyzing your data..."):
        result = st.session_state.rag.ask(user_question)
        
        st.markdown("### 💡 Answer")
        st.write(result["answer"])
        
        if result["sources"]:
            with st.expander("📊 Data Used"):
                for i, source in enumerate(result["sources"], 1):
                    st.text(f"{i}. {source}")

elif user_question:
    st.warning("Please start the AI Assistant first!")