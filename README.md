# DevCrew-AI - Autonomous A2A Multi-Agent Software Engineering Platform

DevCrew-AI is an **Agent-to-Agent (A2A) Autonomous Multi-Agent Software Engineering Platform** designed to convert raw requirements into structured technical specifications and software plans. 

Using collaborative agents powered by **CrewAI**, orchestrated via **LangGraph**, monitored using **LangSmith**, and accelerated with **Redis task queues** and **ChromaDB RAG context**, DevCrew-AI enables automated requirement analysis, architecture drafting, and planning.

---

## ⚡ Unified Platform Flow & Sync

This platform features an interactive **Lead Architect Spec Chat** as the front-end interface, which feeds directly into the database-centric multi-agent simulation.

```mermaid
sequenceDiagram
    autonumber
    actor User as Human-in-the-Loop UI
    participant Architect as Lead Architect Agent
    participant DB as PostgreSQL DB
    participant Crew as Multi-Agent Crew (CrewAI / LangGraph)
    participant Redis as Redis Queue / Workers
    participant RAG as ChromaDB Vector Store
    participant Monitor as LangSmith Tracing

    %% Phase 1: Interactive Scaffolding
    rect rgb(20, 20, 35)
        Note over User, Architect: Phase 1: Interactive Spec Building
        User->>Architect: Conversation & requirements input
        Architect->>DB: Persist chat messages (ChatMessage table)
        Architect->>DB: Write/update specification draft (GeneratedFile table)
        Architect-->>User: SSE Stream response chunk-by-chunk (live append)
    end

    %% Phase 2: Autonomous Multi-Agent Simulation
    rect rgb(30, 20, 50)
        Note over Architect, Redis: Phase 2: A2A Task Orchestration
        User->>Redis: Trigger autonomous simulation job
        Redis->>Crew: Dispatch task queue to background workers
        Crew->>RAG: Query reference schemas and semantic documents
        RAG-->>Crew: Context RAG embeddings
        Crew->>Monitor: Log LLM chains, agent decisions, and tool runs
        Crew->>Crew: Collaborative Agent-to-Agent (A2A) tasks
        Crew->>DB: Save reviews, code blueprints, and execution logs
    end
```

### 1. Interactive Architect Spec Chat
- The user collaborates with the **Lead Technical Architect Agent** in a responsive glassmorphic chat interface.
- Conversational updates stream to the client in real-time using **Server-Sent Events (SSE)**.
- Streamed responses append live to the markdown specification code panel.
- All specifications and chat history are database-centric, saved in PostgreSQL (no local file writes on disk required).

### 2. Autonomous A2A Multi-Agent System (Underlying Framework)
- **CrewAI**: Manages specialized software engineering agents (e.g., Requirement Analyst, Database Architect, Quality Assurance, DevOps).
- **LangGraph**: Orchestrates complex cyclical workflows and conditional logic loops between agents.
- **LangSmith**: Provides production-grade tracing, evaluation, and observability for monitoring complex multi-agent runs, LLM latency, and agent reasoning paths.
- **Redis Queue**: Dispatches heavy simulation and code generation jobs to asynchronous background workers.
- **ChromaDB**: Acts as the RAG layer, storing and retrieving documentation and architectural patterns to feed high-quality context to agents.

---

## Getting Started

1. **Configure Environment Variables**:
   Update `.env` in the root folder:
   ```env
   GROQ_API_KEY=your-groq-key
   POSTGRES_URL=postgresql://user:password@host:port/dbname
   CHROMA_URL=your-chroma-cloud-url
   REDIS_URL=redis://localhost:6379/0
   
   # LangSmith Monitoring (Optional)
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_API_KEY=your-langsmith-key
   LANGCHAIN_PROJECT=devcrew-ai
   ```

2. **Run Server**:
   ```bash
   ./run.sh
   ```

3. **Open Browser**:
   Open `http://localhost:8000/` to start the spec session.
