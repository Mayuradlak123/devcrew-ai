import logging
import queue
import time
from typing import Annotated, Sequence, TypedDict
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, add_messages
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.config import get_stream_writer
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from crewai import Agent, Crew, Task, Process, LLM
from app.config import settings

logger = logging.getLogger("agent_system")

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    project_id: str
    current_prompt: str
    requirements_summary: str
    architecture_design: str
    review_feedback: str
    review_passed: bool
    iteration_count: int
    compilation_output: str

# Helper to create LLM for graph nodes
def get_node_llm():
    api_key = settings.GROQ_API_KEY
    
    return LLM(
        model="groq/llama-3.3-70b-versatile",
        api_key=api_key,
        temperature=0.2,
        base_url="https://api.groq.com/openai/v1"
    )

# Node 1: Analyze Requirements
def analyze_requirements_node(state: AgentState):
    prompt = state["current_prompt"]
    
    # Notify start of analyzing state
    writer = get_stream_writer()
    if writer:
        writer({"status": "analyzing"})
        writer({"chunk": "\n\n🤖 **[Requirements Analyst]**:\n"})
        
    llm = get_node_llm()
    
    analyst = Agent(
        role="Requirements Analyst",
        goal="Deconstruct and structure functional and non-functional requirements from raw prompts",
        backstory="A detailed-oriented systems analyst skilled at converting vague user request prompts into precise requirements specifications.",
        llm=llm,
        verbose=True
    )
    
    analysis_task = Task(
        description=f"Analyze and summarize functional and non-functional requirements for: {prompt}",
        expected_output="A list of functional constraints, core features, and user system requirements.",
        agent=analyst
    )
    
    crew = Crew(agents=[analyst], tasks=[analysis_task], verbose=True)
    result = crew.kickoff()
    
    # Stream result in simulated real-time chunks
    if writer:
        content = str(result)
        chunk_size = 20
        for i in range(0, len(content), chunk_size):
            writer({"chunk": content[i:i+chunk_size]})
            time.sleep(0.01)
            
    return {
        "requirements_summary": str(result),
        "iteration_count": 0
    }

# Node 2: Design Architecture
def design_architecture_node(state: AgentState):
    requirements = state["requirements_summary"]
    feedback = state.get("review_feedback", "")
    iteration = state.get("iteration_count", 0) + 1
    
    # Notify start of designing state
    writer = get_stream_writer()
    if writer:
        writer({"status": "designing", "iteration": iteration})
        writer({"chunk": f"\n\n🤖 **[Lead Technical Architect (Iteration {iteration})]**:\n"})
        
    llm = get_node_llm()
    
    architect = Agent(
        role="Lead Technical Architect",
        goal="Design database models, API specs, and technical system architectures",
        backstory="A seasoned cloud architect who specializes in schema modeling, routing, scaling, and tech stack configurations.",
        llm=llm,
        verbose=True
    )
    
    desc = f"Design the system architecture based on these requirements:\n{requirements}"
    if feedback:
        desc += f"\n\nPlease address the following auditor feedback from iteration {iteration - 1}:\n{feedback}"
        
    design_task = Task(
        description=desc,
        expected_output="Technical design proposal listing database schema suggestions, API endpoints structure, and stack selection.",
        agent=architect
    )
    
    crew = Crew(agents=[architect], tasks=[design_task], verbose=True)
    result = crew.kickoff()
    
    # Stream result in simulated real-time chunks
    if writer:
        content = str(result)
        chunk_size = 20
        for i in range(0, len(content), chunk_size):
            writer({"chunk": content[i:i+chunk_size]})
            time.sleep(0.01)
            
    return {
        "architecture_design": str(result),
        "iteration_count": iteration
    }

# Node 3: Review Specifications (Audit)
def review_specifications_node(state: AgentState):
    requirements = state["requirements_summary"]
    design = state["architecture_design"]
    iteration = state.get("iteration_count", 1)
    
    # Notify start of auditing state
    writer = get_stream_writer()
    if writer:
        writer({"status": "auditing"})
        writer({"chunk": "\n\n🤖 **[Senior Quality Auditor]**:\n"})
        
    llm = get_node_llm()
    
    auditor = Agent(
        role="Senior Quality Auditor",
        goal="Perform rigorous audits on requirements and architecture design to find gaps or security risks",
        backstory="A safety and quality-focused reviewer who inspects database designs for normalization and APIs for RESTful correctness.",
        llm=llm,
        verbose=True
    )
    
    audit_task = Task(
        description=f"Review the following requirements and architecture proposal:\n\nRequirements:\n{requirements}\n\nArchitecture Design:\n{design}",
        expected_output="An audit assessment. If there are crucial issues, detail them. If the design is complete, output 'PASSED'.",
        agent=auditor
    )
    
    crew = Crew(agents=[auditor], tasks=[audit_task], verbose=True)
    result = str(crew.kickoff()).strip()
    
    # Stream result in simulated real-time chunks
    if writer:
        content = result
        chunk_size = 20
        for i in range(0, len(content), chunk_size):
            writer({"chunk": content[i:i+chunk_size]})
            time.sleep(0.01)
            
    # Check if passed or maximum iterations reached to avoid infinite loops
    passed = "PASSED" in result.upper() or iteration >= 2
    feedback = "" if passed else result
    
    return {
        "review_passed": passed,
        "review_feedback": feedback
    }

# Node 4: Compile Specifications
def compile_specifications_node(state: AgentState):
    requirements = state["requirements_summary"]
    design = state["architecture_design"]
    
    # Notify start of compiling state
    writer = get_stream_writer()
    if writer:
        writer({"status": "compiling"})
        writer({"chunk": "\n\n🤖 **[Senior Technical Spec Writer]**:\n"})
        
    llm = get_node_llm()
    
    writer_agent = Agent(
        role="Senior Technical Spec Writer",
        goal="Compile system analysis and architectures into a professional, cohesive technical spec document",
        backstory="A documentation engineering expert who organizes system components into structured markdown README layouts.",
        llm=llm,
        verbose=True
    )
    
    write_task = Task(
        description=f"Compile the system specifications into a single, cohesive Markdown block. Include the requirement summary and the architectural design.\n\nRequirements Summary:\n{requirements}\n\nArchitecture Design:\n{design}",
        expected_output="A professional system specification README markdown block.",
        agent=writer_agent
    )
    
    crew = Crew(agents=[writer_agent], tasks=[write_task], verbose=True)
    result = crew.kickoff()
    
    # Stream result in simulated real-time chunks
    if writer:
        content = str(result)
        chunk_size = 20
        for i in range(0, len(content), chunk_size):
            writer({"chunk": content[i:i+chunk_size]})
            time.sleep(0.01)
            
    return {
        "compilation_output": str(result),
        "messages": [AIMessage(content=str(result))]
    }

# Route rule after review
def route_after_review(state: AgentState):
    if state.get("review_passed", True):
        return "compile"
    else:
        return "design"

# Build the LangGraph State Graph
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("analyze_requirements", analyze_requirements_node)
workflow.add_node("design_architecture", design_architecture_node)
workflow.add_node("review_specifications", review_specifications_node)
workflow.add_node("compile_specifications", compile_specifications_node)

# Set Entry and Edges
workflow.set_entry_point("analyze_requirements")
workflow.add_edge("analyze_requirements", "design_architecture")
workflow.add_edge("design_architecture", "review_specifications")

# Add Conditional Edge from Review
workflow.add_conditional_edges(
    "review_specifications",
    route_after_review,
    {
        "compile": "compile_specifications",
        "design": "design_architecture"
    }
)
workflow.set_finish_point("compile_specifications")

# Create unopened connection pool for PostgresSaver checkpointer
db_url = settings.POSTGRES_URL
if not db_url:
    db_url = f"postgresql://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"

pool = ConnectionPool(
    conninfo=db_url,
    max_size=10,
    open=False,
    kwargs={"autocommit": True, "row_factory": dict_row}
)

checkpointer = PostgresSaver(pool)
compiled_app = workflow.compile(checkpointer=checkpointer)

def init_postgres_checkpointer():
    """Initializes the ConnectionPool and verifies Postgres checkpointer tables."""
    try:
        logger.info("Opening PostgresSaver checkpointer connection pool...")
        pool.open()
        checkpointer.setup()
        logger.info("PostgresSaver checkpointer tables verified/created successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize PostgresSaver checkpointer: {e}")

def run_langgraph_crew_workflow(
    project_id: str,
    message: str,
    history_messages: list,
    token_queue: queue.Queue
) -> dict:
    """
    Executes the LangGraph compiled state machine with CrewAI in a thread-safe way.
    """
    # Build initial messages array
    lc_messages = []
    for m in history_messages:
        if m["role"] == "user":
            lc_messages.append(HumanMessage(content=m["content"]))
        else:
            lc_messages.append(AIMessage(content=m["content"]))
    lc_messages.append(HumanMessage(content=message))
    
    config = {"configurable": {"thread_id": project_id}}
    initial_state = {
        "messages": lc_messages,
        "project_id": project_id,
        "current_prompt": message
    }
    
    compilation_output = ""
    
    # Run the compiled StateGraph stream using updates and custom writer events
    for namespace, data in compiled_app.stream(initial_state, config=config, stream_mode=["updates", "custom"]):
        if namespace == "custom":
            if "status" in data:
                token_queue.put({"status": data["status"]})
            if "chunk" in data:
                token_queue.put(data["chunk"])
        elif namespace == "updates":
            if "compile_specifications" in data:
                compilation_output = data["compile_specifications"].get("compilation_output", "")
                
    return {
        "compilation_output": compilation_output
    }
