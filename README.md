# DevCrew-AI - Autonomous A2A Multi-Agent Software Engineering Platform

DevCrew-AI is an **Agent-to-Agent (A2A) Autonomous Multi-Agent Software Engineering Platform** designed to convert raw requirements into structured technical specifications and software plans. 

Using collaborative agents powered by **CrewAI** (orchestrated via **LangGraph**) or **Microsoft AutoGen**, monitored using **LangSmith**, and accelerated with **Redis task queues** and **ChromaDB RAG context**, DevCrew-AI enables automated requirement analysis, architecture drafting, and planning.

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

---

## 🚀 Key Features & Capabilities

### 1. Dual-Workflow Orchestration Toggle
- **LangGraph + CrewAI**: Utilizes state graphs and specialized CrewAI agents (Requirements Analyst, Lead Architect, Quality Auditor, Spec Writer) to execute structured, cyclical cycles of design, audit, and compilation.
- **Microsoft AutoGen**: Utilizes group chat managers and custom speaker selection routing to coordinate cooperative agent dialogue turns.
- A seamless toggle in the frontend chat dashboard allows switching between the two orchestration backends on the fly.

### 2. Real-Time Visual Workflow Stepper & Progress Log
- Integrates a responsive visual stepper in the chat panel indicating the currently active phase:
  1. **Analyze** (Requirements Analysis)
  2. **Design** (System Architecture Design)
  3. **Audit** (Quality Assurance & Review)
  4. **Compile** (Cohesive Spec Document Compilation)
- Animates the currently active agent step (pulse glow), highlights completed steps (emerald green), and signals errors in red.
- Streams live, detailed agent execution dialogue turns (including custom headers like `🤖 **[Requirements Analyst]**:`) into the chat window, serving as a live visual execution log.

### 3. System-Wide Circuit Breakers & Fail-Fast
- Integrates the circuit breaker pattern to prevent cascading timeouts and resource exhaustion when downstream dependencies fail:
  - `llm_circuit_breaker`: Monitors and protects external LLM APIs (Groq) against consecutive failures (e.g. invalid keys, budget limits).
  - `db_circuit_breaker`: Safeguards database transactions and session writes (e.g. saving compilation spec files).
  - `chroma_circuit_breaker`: Guards remote vector database connections.
- Automatically trips open on consecutive errors, fail-fast rejecting subsequent requests with a descriptive cooldown message returned immediately to the frontend.

### 4. Telemetry Opt-Out & Compatibility Patches
- **Telemetry Bypass**: Programmatically disables CrewAI's default telemetry reporting to prevent long 30-second network timeouts when connecting from restricted environments.
- **API Call Sanitization**: Monkey-patches crewAI caching to strip unsupported prompt-caching fields (such as `cache_breakpoint`) from system messages before passing them to the Groq API, resolving JSON parameter validation failures.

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
