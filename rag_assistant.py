from langchain_community.llms import Ollama
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_classic.text_splitter import CharacterTextSplitter
from langchain_classic.chains.retrieval_qa.base import RetrievalQA
from langchain_core.prompts import PromptTemplate
import sqlite3
from datetime import datetime
from expense_tracker import ExpenseManager, Expense
from database import Database
import os
class ExpenseRAG:
    def __init__(self, db_path="expenses.db"):
        self.db_path = db_path
        
        # Check if running locally or cloud
        self.is_local = os.path.exists("/.dockerenv") == False  # Simple check
        
        if self.is_local:
            try:
                self._init_ollama()
                self.available = True
            except:
                self.available = False
        else:
            self.available = False
            self.message = "AI Assistant requires local Ollama (not available on cloud)"
    
    def _init_ollama(self):
        """Initialize Ollama components"""
        from langchain_community.llms import Ollama
        from langchain_community.embeddings import OllamaEmbeddings
        
        self.llm = Ollama(model="llama3.2")
        self.embeddings = OllamaEmbeddings(model="llama3.2")
        # ... rest of initialization
    
    def ask(self, question):
        if not self.available:
            return {
                "answer": f"🤖 AI Assistant unavailable: {getattr(self, 'message', 'Ollama not running')}\n\nTo use AI:\n1. Install Ollama: ollama.com\n2. Run: ollama serve\n3. Run app locally: streamlit run app.py",
                "sources": []
            }
    
    def _get_all_expense_text(self):
        """Convert expenses to text for embedding"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            SELECT e.amount, e.category, e.description, e.date, u.name 
            FROM expenses e 
            JOIN users u ON e.user_id = u.id
        """)
        
        documents = []
        for row in cursor.fetchall():
            amount, category, desc, date, user = row
            text = f"User {user} spent ${amount} on {category} for {desc} on {date}"
            documents.append(text)
        
        conn.close()
        return documents
    
    def _build_vectorstore(self):
        """Create searchable vector database"""
        documents = self._get_all_expense_text()
        
        if not documents:
            # Empty dummy document
            documents = ["No expenses yet"]
        
        # Split into chunks (not needed for short texts, but good practice)
        text_splitter = CharacterTextSplitter(
            chunk_size=200,
            chunk_overlap=0
        )
        texts = text_splitter.create_documents(documents)
        
        # Create vector store
        vectorstore = Chroma.from_documents(
            documents=texts,
            embedding=self.embeddings,
            persist_directory="./chroma_db"
        )
        
        return vectorstore
    
    def _create_chain(self):
        """Create RAG question-answering chain"""
        
        prompt_template = """
        You are a personal finance assistant with access to the user's expense data.
        
        Context from user's expenses:
        {context}
        
        User Question: {question}
        
        Provide specific, data-driven advice based on their actual spending habits.
        Be concise and actionable. If you don't have enough data, say so.
        
        Answer:
        """
        
        PROMPT = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"]
        )
        
        chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(
                search_kwargs={"k": 5}  # Top 5 relevant expenses
            ),
            return_source_documents=True,
            chain_type_kwargs={"prompt": PROMPT}
        )
        
        return chain
    
    def ask(self, question):
        """Ask question about expenses"""
        try:
            result = self.qa_chain.invoke({"query": question})
            
            answer = result["result"]
            sources = result.get("source_documents", [])
            
            return {
                "answer": answer,
                "sources": [doc.page_content for doc in sources]
            }
        except Exception as e:
            return {
                "answer": f"Error: {str(e)}. Make sure Ollama is running!",
                "sources": []
            }
    
    def refresh_data(self):
        """Reload expenses if new data added"""
        self.vectorstore = self._build_vectorstore()
        self.qa_chain = self._create_chain()


# Simple test
if __name__ == "__main__":
    rag = ExpenseRAG()
    
    while True:
        q = input("\nAsk about your expenses (or 'quit'): ")
        if q.lower() == 'quit':
            break
        
        result = rag.ask(q)
        print(f"\n🤖 AI: {result['answer']}")
        print(f"\n📊 Based on: {result['sources'][:2]}")  # Show top 2 sources