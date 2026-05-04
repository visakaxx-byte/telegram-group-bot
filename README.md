# Telegram Group Bot

> AI-powered intelligent customer service system for Telegram groups

## Project Overview

This is a Telegram group-based customer service automation system that uses AI to automatically respond to merchant inquiries in group chats, with seamless handoff to human agents when needed.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (React + Vite)                   │
│  - Group Management  - Conversations  - Tickets  - Stats     │
└────────────────────────┬────────────────────────────────────┘
                         │ WebSocket + REST API
┌────────────────────────▼────────────────────────────────────┐
│                   Backend (FastAPI)                          │
│  - GroupManager  - MessageProcessor  - ConversationManager   │
│  - TicketManager  - RAGEngine  - Translator                  │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                      Data Layer                              │
│  - PostgreSQL  - Redis  - ChromaDB  - LLM API               │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                  Telegram Bot (Telethon)                     │
│  - Event Listening  - Message Sending  - Member Management   │
└─────────────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|------------|
| **Bot Client** | Telethon + Official Bot Token |
| **Backend** | FastAPI + Python 3.10+ |
| **Frontend** | React 18 + Vite + Zustand + shadcn/ui |
| **Database** | PostgreSQL 15 |
| **Cache** | Redis 7 |
| **Vector DB** | ChromaDB |
| **LLM** | Doubao (豆包) |
| **Deployment** | Docker Compose |

## Directory Structure

```
telegram-group-bot/
├── backend/              # FastAPI backend
│   ├── bot/              # Bot client (Telethon)
│   ├── group/            # Group management
│   ├── message/          # Message processing
│   ├── conversation/     # Conversation management
│   ├── service/          # Human service
│   ├── rag/              # RAG engine
│   ├── intent/           # Intent analysis
│   ├── translation/      # Translation
│   ├── database/         # Database models & schema
│   ├── api/              # API routes
│   ├── config/           # Configuration
│   ├── utils/            # Utilities
│   └── main.py           # Entry point
├── frontend/             # React frontend
│   └── src/
│       ├── pages/        # Page components
│       ├── components/   # UI components
│       ├── stores/       # Zustand stores
│       └── services/     # API services
├── docs/                 # Documentation
├── scripts/              # Utility scripts
├── config/               # Configuration files
└── docker-compose.dev.yml
```

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL 15+
- Redis 7+
- Telegram Bot Token (from @BotFather)

### 1. Clone Repository

```bash
git clone git@github.com:visakaxx-byte/telegram-group-bot.git
cd telegram-group-bot
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy config template
cp ../config/config.example.yaml ../config/config.yaml

# Edit config.yaml with your credentials
# - BOT_TOKEN
# - DATABASE_URL
# - LLM_API_KEY
# etc.

# Initialize database
python scripts/init_db.py

# Run backend
python main.py
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

### 4. Docker Setup (Alternative)

```bash
# Copy and edit config
cp config/config.example.yaml config/config.yaml

# Start all services
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose -f docker-compose.dev.yml logs -f
```

## Configuration

Edit `config/config.yaml`:

```yaml
bot:
  token: "YOUR_BOT_TOKEN"
  mode: "bot"  # or "user"

database:
  host: "localhost"
  port: 5433
  database: "telegram_group_bot"

llm:
  provider: "doubao"
  api_key: "YOUR_API_KEY"
  model: "doubao-pro-32k"

rag:
  enabled: true
  top_k: 3

translation:
  enabled: true
  source_lang: "zh"
  target_lang: "ru"
```

## Core Features

### MVP Features
- ✅ Group management (create/list groups)
- ✅ Auto-reply with RAG + Reply Chain
- ✅ Message logging (all group messages)
- ✅ Conversation thread tracking
- ✅ Human service requests
- ✅ Ticket management
- ✅ Human takeover via Bot account
- ✅ Real-time WebSocket updates
- ✅ Multi-language translation (Chinese ↔ Russian)

### Database Schema

8 core tables:
- `groups` - Telegram groups
- `merchants` - Merchants/customers
- `group_members` - Group membership
- `messages` - All messages
- `conversations` - Conversation threads
- `tickets` - Service tickets
- `knowledge_docs` - Knowledge base
- `system_logs` - System logs

## API Endpoints

### REST API
- `GET /api/groups` - List groups
- `GET /api/conversations` - List conversations
- `GET /api/tickets` - List tickets
- `POST /api/tickets/{id}/claim` - Claim ticket
- `POST /api/messages` - Send message

### WebSocket
- `ws://localhost:8001/ws/frontend` - Frontend real-time updates
- `ws://localhost:8001/ws/bot` - Bot event stream

## Development

### Run Tests

```bash
cd backend
pytest
```

### Code Style

```bash
# Format code
black .
isort .

# Lint
flake8 .
mypy .
```

### Database Migrations

```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head
```

## Deployment

See `docs/DEPLOYMENT.md` for production deployment guide.

## Documentation

- [System Design](docs/SYSTEM_DESIGN.md) - Architecture and design decisions
- [Frontend Spec](docs/FRONTEND_SPEC.md) - Frontend implementation details
- [API Documentation](http://localhost:8001/docs) - Interactive API docs (when running)

## License

MIT

## Contact

For questions or support, please open an issue on GitHub.
