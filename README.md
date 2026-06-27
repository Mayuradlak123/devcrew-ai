# DevCrew-AI - Autonomous A2A Multi-Agent Software Engineering Platform

DevCrew-AI is an **Agent-to-Agent (A2A) Autonomous Multi-Agent Software Engineering Platform** designed to convert raw requirements into structured technical specifications and software plans. 

Through a simple web dashboard, you can collaborate with AI agents to build, review, and compile developer specifications (like `README.md` files) using two advanced agent orchestration backends: **LangGraph + CrewAI** or **Microsoft AutoGen**.

---

## ⚡ Simplified Architecture & Workflows

Below is the simple sequence flow of how a user interacts with the platform:

```mermaid
sequenceDiagram
    autonumber
    actor User as Human UI
    participant Server as FastAPI Server
    participant DB as PostgreSQL Database
    participant Agents as AI Agent Workflows (LangGraph/AutoGen)

    %% Phase 1: Creating a project
    User->>Server: 1. Create project with initial prompt
    Server->>DB: Save project record
    Server-->>User: Project loaded in dashboard

    %% Phase 2: Running workflows & streaming
    User->>Server: 2. Send prompt update (Choose: LangGraph or AutoGen)
    Server->>Agents: Initiate background agent thread
    loop Agent execution & review loop
        Agents->>Server: Put progress state (e.g. "designing") & Agent text in queue
        Server-->>User: Stream SSE updates to UI (stepper animates, text appends)
    end
    Agents->>DB: Save final compiled specification Markdown
    Server-->>User: SSE streams "done" & UI reloads final document
```

---

## 🗺️ API Endpoints Reference

The FastAPI server exposes the following endpoints to handle frontend interactions:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| **GET** | `/` | Renders the primary dashboard page (`index.html`) with all existing project sessions. |
| **POST** | `/api/projects` | Creates a new project session. Expects JSON containing `{ "name": "...", "prompt": "..." }`. |
| **GET** | `/api/projects/{project_id}` | Fetches full project details (prompt, status, messages history, and generated specs). |
| **DELETE** | `/api/projects/{project_id}` | Permanently deletes a project session and its associated specifications. |
| **GET** | `/api/projects/{project_id}/files/{file_id}/download` | Downloads a specific generated Markdown specification as an attachment. |
| **GET** | `/api/projects/{project_id}/chat/stream` | **SSE Stream Endpoint**: Initiates real-time agent execution. Sends progress status dicts, streams agent dialogue text, runs the review loops, and saves the final spec to the DB. |

---

## 🤖 Detailed Agent Workflows

DevCrew-AI lets you choose between two different agent collaboration frameworks:

### 1. LangGraph + CrewAI Workflow
This workflow uses a structured State Machine graph to move step-by-step between CrewAI agents:
- **Step 1: Requirements Analysis (`analyze_requirements_node`)**: 
  The **Requirements Analyst Agent** reviews your prompt and extracts functional features and constraints.
- **Step 2: System Architecture Design (`design_architecture_node`)**: 
  The **Lead Technical Architect Agent** designs database schemas, API structures, and selects technical stacks based on the requirements.
- **Step 3: Quality Review Audit (`review_specifications_node`)**: 
  The **Senior Quality Auditor Agent** inspects the requirements and designs for bottlenecks or flaws.
  - If any issues are found, the graph **loops back to Step 2** to design a correction (incorporating the Auditor's feedback).
  - If the Auditor is satisfied, it outputs `PASSED` and moves to Step 4.
- **Step 4: Compilation (`compile_specifications_node`)**: 
  The **Senior Technical Spec Writer Agent** compiles the requirements and architectural designs into a cohesive Markdown document.

### 2. Microsoft AutoGen Workflow
This workflow uses a cooperative Group Chat setting:
- Four equivalent agents (**Requirements_Analyst**, **Lead_Technical_Architect**, **Senior_Quality_Auditor**, and **Senior_Spec_Writer**) speak in a shared forum.
- A custom speaker selection function determines who speaks next based on the last message:
  - After you prompt: the Analyst speaks.
  - After the Analyst: the Architect designs.
  - After the Architect: the Auditor reviews.
  - If the Auditor rejects: it routes back to the Architect to fix.
  - If the Auditor outputs `PASSED`: it routes to the Spec Writer to compile and terminate the conversation.

---

## 🛡️ Circuit Breakers (Resilience System)

To prevent the application from crashing, hanging, or spamming external APIs when dependencies are down, DevCrew-AI implements the **Circuit Breaker** pattern (similar to an electrical fuse box):

### 1. LLM Circuit Breaker (`llm_circuit_breaker`)
- **Purpose**: Guards connections to the external LLM API (Groq).
- **Threshold**: **2 consecutive failures** (e.g., restricted key, API rate limits).
- **Behavior**: Once tripped, it transitions to **OPEN** and immediately blocks subsequent LLM requests for **30 seconds** (cooldown period) without trying to hit the API, returning a clean error to the frontend instantly. After 30 seconds, it enters **HALF-OPEN** to test a single trial request.

### 2. Database Circuit Breaker (`db_circuit_breaker`)
- **Purpose**: Guards all PostgreSQL read/write operations and file saves.
- **Threshold**: **3 consecutive failures** (e.g., DB pool timeouts, network latency).
- **Behavior**: If the database crashes or disconnects, it trips and blocks DB queries for **20 seconds**, protecting the application from resource congestion.

### 3. Vector DB Circuit Breaker (`chroma_circuit_breaker`)
- **Purpose**: Protects queries made to the ChromaDB remote vector database.
- **Threshold**: **3 consecutive failures**.
- **Behavior**: Temporarily isolates ChromaDB requests if the service goes down during startup checks or context queries.

---

## 💾 Persistent Checkpointing & Caching System

To ensure production-level durability and low latencies, DevCrew-AI integrates advanced checkpointing and caching layers:

### 1. Persistent State Checkpointer (`PostgresSaver`)
- **How it works**: Replaces the default in-memory `MemorySaver`. When running the LangGraph workflow, execution checkpoints are persisted to a PostgreSQL connection pool (`psycopg_pool.ConnectionPool` with `autocommit=True` and `row_factory=dict_row`).
- **Resilience**: Even if the FastAPI server crashes or restarts mid-workflow, all execution histories, thread messages, and node progress are fully preserved and can be resumed seamlessly.

### 2. Two-Tier Hybrid LLM Caching
To minimize external API costs and latency, the platform uses a hybrid caching layer:
- **Tier 1: Redis Exact-Match Cache (`CustomRedisCache`)**: Intercepts identical prompts and returns cached responses instantly from Redis (< 1ms). Cached keys expire after 7 days.
- **Tier 2: Chroma Remote Semantic Cache (`ChromaSemanticCache`)**: If an exact match is not found in Redis, the cache queries your remote ChromaDB server for semantically similar prompts (distance threshold `0.35`).
  - **Memory Optimization**: Vector embeddings and similarity calculations are processed *remotely* on the ChromaDB cloud. This bypasses client-side PyTorch/transformers imports entirely, preventing virtual memory errors (`WinError 1455`) on local development machines.

---

## 🛠️ Getting Started & Setup

1. **Setup Env Variables**:
   Create a `.env` file in the root folder:
   ```env
   GROQ_API_KEY=your-groq-key
   POSTGRES_URL=postgresql://user:password@host:port/dbname
   CHROMA_URL=your-chroma-cloud-url
   REDIS_URL=redis://localhost:6379/0
   ```

2. **Launch Server**:
   ```bash
   ./run.sh
   ```

3. **Interact**:
   Go to `http://localhost:8000/` in your browser. Choose between **LangGraph** or **AutoGen**, write your application idea, and press Send to see the stepper animate and compile specifications!
