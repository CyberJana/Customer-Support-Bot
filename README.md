# 🤖 AI Customer Support Assistant

> A production-quality, full-stack AI-powered customer support chatbot built with
> **FastAPI**, **Streamlit**, **LangChain**, **ChromaDB**, and **OpenAI-compatible LLMs**.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35-FF4B4B?logo=streamlit)
![LangChain](https://img.shields.io/badge/LangChain-0.2-1C3C3C)
![ChromaDB](https://img.shields.io/badge/ChromaDB-0.5-FF6B35)
![License](https://img.shields.io/badge/License-MIT-green)

---

## ✨ Features

### 💬 Chat Interface
- ChatGPT-like conversational UI
- Real-time AI responses with typing animation
- Conversation memory (last N turns)
- Source citations with similarity scores
- Confidence score indicator per response
- 👍 / 👎 feedback on every AI response
- Follow-up question suggestions
- Export full conversation as PDF
- Dark / Light mode toggle
- Anonymous and authenticated sessions

### 🧠 AI & RAG Pipeline
- **Retrieval-Augmented Generation** (RAG) with ChromaDB
- Semantic search using sentence-transformers (local) or OpenAI embeddings
- Recursive text chunking with configurable size & overlap
- Context-aware prompts with conversation history
- Hallucination reduction via grounded prompts
- Confidence scoring from vector similarity
- Supports PDF, DOCX, TXT, Markdown documents
- OpenAI-compatible API (works with OpenAI, Ollama, LM Studio, etc.)

### 🛠 Admin Dashboard
- Upload knowledge-base documents (PDF / DOCX / TXT / MD)
- Delete / re-index individual documents
- Rebuild entire vector index
- Semantic search test panel
- Create, edit, delete FAQs with categories & tags
- User management table

### 📊 Analytics Dashboard
- KPI cards: messages, conversations, users, documents, response time
- Feedback satisfaction gauge
- Daily activity charts (messages + conversations)
- Response time trend
- Daily feedback breakdown
- FAQ category distribution (pie chart)
- Popular FAQs table

### ❓ FAQ Page
- Browse categorised FAQs
- Full-text search
- View count tracking
- "Ask AI" button (pre-fills chat)

### 🔒 Security
- JWT-based authentication (access tokens)
- bcrypt password hashing
- Role-based access control (user / admin)
- CORS middleware
- Input validation via Pydantic
- Non-root Docker user

---

## 🗂 Project Structure

```
customer-support-bot/
│
├── app.py                    # Streamlit multi-page app
├── main.py                   # FastAPI application
├── config.py                 # Centralised configuration
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
├── LICENSE
│
├── database/
│   ├── database.py           # SQLAlchemy engine + session
│   └── models.py             # ORM models (User, Conversation, Message, …)
│
├── schemas/
│   ├── user.py               # Auth schemas
│   ├── chat.py               # Chat / message schemas
│   ├── document.py           # Document schemas
│   ├── faq.py                # FAQ schemas
│   └── analytics.py          # Analytics schemas
│
├── rag/
│   ├── chunker.py            # Document loading & chunking
│   ├── embedder.py           # Embedding service (ST / OpenAI)
│   ├── retriever.py          # ChromaDB vector store
│   └── pipeline.py           # End-to-end RAG pipeline
│
├── services/
│   ├── auth_service.py
│   ├── chat_service.py
│   ├── document_service.py
│   ├── analytics_service.py
│   └── faq_service.py
│
├── routers/
│   ├── auth.py
│   ├── chat.py
│   ├── documents.py
│   ├── faq.py
│   └── analytics.py
│
├── prompts/
│   └── templates.py          # LangChain prompt templates
│
├── utils/
│   ├── logger.py             # Loguru-based logging
│   ├── security.py           # JWT + bcrypt helpers
│   ├── helpers.py            # General utilities
│   └── pdf_export.py         # ReportLab PDF generation
│
├── frontend/
│   └── pages/
│       ├── chat_page.py      # Chat UI
│       ├── admin_page.py     # Admin dashboard UI
│       ├── analytics_page.py # Analytics UI
│       └── faq_page.py       # FAQ browser UI
│
├── tests/
│   ├── test_api.py           # FastAPI integration tests
│   └── test_rag.py           # RAG unit tests
│
├── knowledge_base/           # Sample documents
│   ├── company_info.txt
│   ├── policies.txt
│   └── sample_faqs.json
│
├── uploads/                  # Uploaded documents (gitignored)
├── logs/                     # Application logs (gitignored)
└── data/                     # SQLite DB + ChromaDB (gitignored)
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- An OpenAI API key **or** a local LLM endpoint (Ollama, LM Studio)
- Git

### 1 — Clone & setup

```bash
git clone https://github.com/your-org/ai-customer-support.git
cd ai-customer-support

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2 — Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set at minimum:

```env
OPENAI_API_KEY=sk-your-key-here
SECRET_KEY=your-random-secret-32-chars
```

> **No OpenAI key?** Set `EMBEDDING_PROVIDER=sentence_transformers` (default) and
> point `OPENAI_BASE_URL` to a local Ollama instance.

### 3 — Start the backend

```bash
python main.py
# or
uvicorn main:app --reload --port 8000
```

API docs available at: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4 — Start the frontend

```bash
streamlit run app.py
```

Open: [http://localhost:8501](http://localhost:8501)

**Default admin login:** `admin` / `admin123` *(change immediately!)*

---

## 🐳 Docker Deployment

```bash
# Copy and edit environment
cp .env.example .env
# Edit .env with your API keys

# Build and start both services
docker-compose up -d --build

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

- Backend: [http://localhost:8000](http://localhost:8000)
- Frontend: [http://localhost:8501](http://localhost:8501)

---

## 📚 Loading Your Knowledge Base

### Via Admin UI
1. Login as admin
2. Go to **📁 Admin → Documents**
3. Upload PDF / DOCX / TXT files
4. Documents are automatically chunked and indexed

### Via API
```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@company_handbook.pdf" \
  -F "category=Policy" \
  -F "description=Main company handbook"
```

### Load sample knowledge base
```bash
# Get admin token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -d "username=admin&password=admin123" | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Upload sample files
for f in knowledge_base/*.txt; do
  curl -X POST http://localhost:8000/api/v1/documents/upload \
    -H "Authorization: Bearer $TOKEN" \
    -F "file=@$f"
done
```

---

## 🔧 Configuration Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI (or compatible) API key |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | LLM API endpoint (override for Ollama) |
| `LLM_MODEL` | `gpt-3.5-turbo` | Model name |
| `EMBEDDING_PROVIDER` | `sentence_transformers` | `sentence_transformers` or `openai` |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence Transformers model |
| `CHUNK_SIZE` | `1000` | Characters per document chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `TOP_K_RESULTS` | `5` | Max retrieved chunks per query |
| `SIMILARITY_THRESHOLD` | `0.3` | Min similarity score to include |
| `SECRET_KEY` | — | JWT signing secret (change!) |
| `ADMIN_PASSWORD` | `admin123` | Default admin password (change!) |

### Using Ollama (local LLM)

```env
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_API_KEY=ollama
LLM_MODEL=llama3
EMBEDDING_PROVIDER=sentence_transformers
```

---

## 🧪 Running Tests

```bash
# Run all tests with coverage
pytest tests/ -v --cov=. --cov-report=term-missing

# Run only unit tests (no API)
pytest tests/test_rag.py -v

# Run only API tests
pytest tests/test_api.py -v
```

---

## 📡 API Documentation

Interactive Swagger UI: `http://localhost:8000/docs`

### Key Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/auth/register` | Register new user |
| `POST` | `/api/v1/auth/login` | Login (returns JWT) |
| `GET` | `/api/v1/auth/me` | Current user info |
| `POST` | `/api/v1/chat/` | Send message (anonymous) |
| `POST` | `/api/v1/chat/authenticated` | Send message (authenticated) |
| `GET` | `/api/v1/chat/{id}/messages` | Conversation history |
| `POST` | `/api/v1/chat/feedback` | Submit feedback |
| `POST` | `/api/v1/documents/upload` | Upload document (admin) |
| `GET` | `/api/v1/documents/` | List documents |
| `GET` | `/api/v1/documents/search` | Semantic search |
| `DELETE` | `/api/v1/documents/{id}` | Delete document (admin) |
| `POST` | `/api/v1/documents/rebuild` | Rebuild vector index (admin) |
| `GET` | `/api/v1/faq/` | List FAQs |
| `GET` | `/api/v1/faq/search` | Search FAQs |
| `POST` | `/api/v1/faq/` | Create FAQ (admin) |
| `GET` | `/api/v1/analytics/summary` | Analytics data (admin) |
| `GET` | `/health` | Health check |

### Example: Send a chat message

```bash
curl -X POST http://localhost:8000/api/v1/chat/ \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is your return policy?",
    "use_rag": true
  }'
```

Response:
```json
{
  "message_id": "uuid",
  "conversation_id": "uuid",
  "response": "We offer a 30-day money-back guarantee...",
  "sources": [
    {
      "filename": "policies.txt",
      "content_snippet": "30-Day Money-Back Guarantee...",
      "similarity_score": 0.89
    }
  ],
  "confidence_score": 0.89,
  "response_time_ms": 1240,
  "tokens_used": 312,
  "follow_up_questions": [
    "How long does the refund take to process?",
    "Are there any non-refundable items?"
  ]
}
```

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Streamlit Frontend                       │
│         Chat UI │ Admin │ Analytics │ FAQ                   │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP REST
┌────────────────────────▼────────────────────────────────────┐
│                     FastAPI Backend                          │
│    Auth │ Chat │ Documents │ FAQ │ Analytics routers         │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                  RAG Pipeline                         │   │
│  │  Query → Embed → ChromaDB Search → Context + LLM     │   │
│  └─────────┬──────────────┬────────────────────────────┘   │
│            │              │                                  │
│    ┌───────▼──────┐  ┌────▼────────────┐                   │
│    │  ChromaDB    │  │  LLM (OpenAI/   │                   │
│    │  (vectors)   │  │  Ollama/etc.)   │                   │
│    └──────────────┘  └────────────────┘                   │
│                                                              │
│    ┌──────────────────────────────┐                         │
│    │      SQLite Database         │                         │
│    │  Users│Conversations│Messages│                         │
│    │  Documents│FAQs│Analytics    │                         │
│    └──────────────────────────────┘                         │
└─────────────────────────────────────────────────────────────┘
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Commit your changes: `git commit -m 'Add amazing feature'`
4. Push: `git push origin feature/amazing-feature`
5. Open a Pull Request

Please run tests before submitting: `pytest tests/ -v`

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgements

- [LangChain](https://langchain.com) — LLM orchestration framework
- [ChromaDB](https://trychroma.com) — Open-source vector database
- [Sentence Transformers](https://sbert.net) — Local embedding models
- [FastAPI](https://fastapi.tiangolo.com) — Modern Python web framework
- [Streamlit](https://streamlit.io) — Rapid ML app development
