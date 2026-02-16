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
import requests
class ExpenseRAG:
    def __init__(self, db_path="expenses.db"):
        self.db_path = db_path
        self.available = False
        self.qa_chain = None
        self.message = ""
        
        # Check if Ollama is running
        if not self._check_ollama():
            self.message = "Ollama is not running. Please run 'ollama serve' in terminal."
            return
        
        try:
            self._init_ollama()
            self.available = True
            self.message = "AI Assistant ready!"
        except Exception as e:
            self.message = f"Failed to initialize AI: {str(e)}"
    
    def _check_ollama(self):
        """Check if Ollama server is running"""
        try:
            response = requests.get("http://localhost:11434", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def _init_ollama(self):
        """Initialize Ollama components"""
        self.llm = Ollama(model="llama3.2")
        self.embeddings = OllamaEmbeddings(model="llama3.2")
        self.vectorstore = self._build_vectorstore()
        self.qa_chain = self._create_chain()
    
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
            documents = ["No expenses yet"]
        
        text_splitter = CharacterTextSplitter(
            chunk_size=200,
            chunk_overlap=0
        )
        texts = text_splitter.create_documents(documents)
        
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
                search_kwargs={"k": 5}
            ),
            return_source_documents=True,
            chain_type_kwargs={"prompt": PROMPT}
        )
        
        return chain
    
    def ask(self, question):
        """Ask question about expenses"""
        if not self.available or self.qa_chain is None:
            return {
                "answer": f"🤖 AI Assistant unavailable: {self.message}\n\nTo use AI:\n1. Install Ollama: https://ollama.com\n2. Open terminal and run: ollama serve\n3. Keep it running\n4. Refresh this page",
                "sources": []
            }
        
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
                "answer": f"Error during query: {str(e)}",
                "sources": []
            }
    
    def refresh_data(self):
        """Reload expenses if new data added"""
        if not self.available:
            return False
        
        try:
            self.vectorstore = self._build_vectorstore()
            self.qa_chain = self._create_chain()
            return True
        except Exception as e:
            self.message = f"Failed to refresh: {str(e)}"
            return False


# Simple test
if __name__ == "__main__":
    rag = ExpenseRAG()
    print(f"Status: {rag.message}")
    print(f"Available: {rag.available}")
    
    if rag.available:
        while True:
            q = input("\nAsk about your expenses (or 'quit'): ")
            if q.lower() == 'quit':
                break
            
            result = rag.ask(q)
            print(f"\n🤖 AI: {result['answer']}")
    else:
        print("Please start Ollama first: ollama serve")