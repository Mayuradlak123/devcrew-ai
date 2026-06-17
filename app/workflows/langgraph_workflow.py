import logging
import queue
from typing import Annotated, Sequence, TypedDict
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage
from langchain_core.callbacks import BaseCallbackHandler
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, add_messages
from langgraph.checkpoint.memory import MemorySaver
from crewai import Agent, Crew, Task, Process

logger = logging.getLogger("agent_system")

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    project_id: str
    current_prompt: str

class QueueCallbackHandler(BaseCallbackHandler):
    def __init__(self, q: queue.Queue):
        self.q = q
        
    def on_llm_new_token(self, token: str, **kwargs) -> None:
        if token:
            self.q.put(token)

# Custom Node for CrewAI execution
def call_crew_node(state: AgentState):
    prompt = state["current_prompt"]
    project_id = state["project_id"]
    
    # Fetch active token queue from registry
    token_queue = active_queues.get(project_id)
    callbacks = [QueueCallbackHandler(token_queue)] if token_queue else []
    
    from app.config import settings
    api_key = settings.GROQ_API_KEY
    
    # Instantiate LLM with streaming callbacks
    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        groq_api_key=api_key,
        temperature=0.2,
        streaming=True,
        callbacks=callbacks
    )
    
    # Define CrewAI Agents
    architect = Agent(
        role="Lead Technical Architect",
        goal="Analyze requirements and design high-quality, scalable system architectures",
        backstory="An expert technical architect with decades of experience designing database schemas, API specs, and system integrations.",
        llm=llm,
        verbose=True
    )
    
    writer = Agent(
        role="Senior Technical Spec Writer",
        goal="Compile technical architectures into clean, comprehensive, and well-structured Markdown specification documents",
        backstory="A seasoned documentation specialist who excels at organizing complex technical components into professional README.md structures.",
        llm=llm,
        verbose=True
    )
    
    # Define Tasks
    architect_task = Task(
        description=f"Analyze the following requirements and design the system architecture. Prompt: {prompt}",
        expected_output="Detailed system design including database schema suggestions and API design.",
        agent=architect
    )
    
    write_task = Task(
        description="Compile the architect's system design into a clean Markdown block format suitable for appending to a README.md file.",
        expected_output="A structured markdown document containing the system specification details.",
        agent=writer
    )
    
    # Run Crew
    crew = Crew(
        agents=[architect, writer],
        tasks=[architect_task, write_task],
        process=Process.sequential,
        verbose=True
    )
    
    result = crew.kickoff()
    
    # Return updated messages state
    return {
        "messages": [AIMessage(content=str(result))]
    }

# Build and compile graph with a global MemorySaver checkpointer
workflow = StateGraph(AgentState)
workflow.add_node("call_crew", call_crew_node)
workflow.set_entry_point("call_crew")
workflow.set_finish_point("call_crew")

memory_store = MemorySaver()
compiled_app = workflow.compile(checkpointer=memory_store)

# Global registry to pass token queues to the agent node dynamically
active_queues = {}

def run_langgraph_crew_workflow(
    project_id: str,
    message: str,
    history_messages: list,
    token_queue: queue.Queue
):
    """
    Executes the LangGraph compiled state machine with CrewAI in a thread-safe way.
    """
    # Register active queue
    active_queues[project_id] = token_queue
    try:
        # Build initial messages array
        lc_messages = []
        for m in history_messages:
            if m["role"] == "user":
                lc_messages.append(HumanMessage(content=m["content"]))
            else:
                lc_messages.append(AIMessage(content=m["content"]))
        lc_messages.append(HumanMessage(content=message))
        
        config = {"configurable": {"thread_id": project_id}}
        compiled_app.invoke({
            "messages": lc_messages,
            "project_id": project_id,
            "current_prompt": message
        }, config=config)
    finally:
        # Clean up queue registration
        if project_id in active_queues:
            del active_queues[project_id]
