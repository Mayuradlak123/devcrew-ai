import logging
import queue
import time
from typing import List, Dict
import autogen
from autogen import AssistantAgent, UserProxyAgent, GroupChat, GroupChatManager

logger = logging.getLogger("agent_system")

def run_autogen_spec_workflow(
    project_id: str,
    initial_prompt: str,
    api_key: str,
    token_queue: queue.Queue = None
) -> str:
    """
    Executes the A2A state machine and cyclical review loops using Microsoft AutoGen,
    streaming agent dialogue turns in real-time to the token_queue.
    """
    
    # 1. Setup AutoGen LLM configuration for Groq API (OpenAI-compatible)
    llm_config = {
        "config_list": [
            {
                "model": "llama-3.3-70b-versatile",
                "api_key": api_key,
                "base_url": "https://api.groq.com/openai/v1",
                "api_type": "openai",
                "temperature": 0.2
            }
        ],
        "cache_seed": None  # Disable caching to ensure real-time evaluation
    }

    # 2. Define the Agents
    user_proxy = UserProxyAgent(
        name="User_Proxy",
        system_message="A proxy representing the human user initiating system designs.",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=10,
        code_execution_config=False
    )

    analyst = AssistantAgent(
        name="Requirements_Analyst",
        system_message=(
            "You are a Requirements Analyst.\n"
            "Your task is to analyze user prompts and extract functional requirements and system constraints.\n"
            "Format requirements cleanly as bulleted points."
        ),
        llm_config=llm_config
    )

    architect = AssistantAgent(
        name="Lead_Technical_Architect",
        system_message=(
            "You are a Lead Technical Architect.\n"
            "Your task is to design database models, API specs, and technical system architectures based on requirements.\n"
            "You must review any audit feedback if provided and correct database designs or APIs accordingly."
        ),
        llm_config=llm_config
    )

    auditor = AssistantAgent(
        name="Senior_Quality_Auditor",
        system_message=(
            "You are a Senior Quality Auditor.\n"
            "Your task is to review the requirements and the architect's design proposal.\n"
            "Inspect designs for bottlenecks, normalization, and security risks.\n"
            "If the design is complete and has no flaws, output exactly 'PASSED'.\n"
            "If issues are found, list them clearly so the architect can address them."
        ),
        llm_config=llm_config
    )

    writer = AssistantAgent(
        name="Senior_Spec_Writer",
        system_message=(
            "You are a Senior Spec Writer.\n"
            "Your task is to compile the finalized requirements and design specs into a clean Markdown README.md document."
        ),
        llm_config=llm_config
    )

    # 3. Custom speaker selection function to implement cyclical conditional routing edges
    # This mirrors LangGraph's review ➔ design (if failed) / review ➔ compile (if passed) flow
    def custom_speaker_selection_func(last_speaker, groupchat):
        messages = groupchat.messages
        if not messages:
            return analyst
            
        if last_speaker == user_proxy:
            return analyst
        elif last_speaker == analyst:
            return architect
        elif last_speaker == architect:
            return auditor
        elif last_speaker == auditor:
            # Read the last message from the Auditor agent
            last_message_content = messages[-1]["content"]
            if "PASSED" in last_message_content.upper():
                return writer
            else:
                logger.info("Quality Audit failed. Routing back to Lead_Technical_Architect to address gaps.")
                return architect
        elif last_speaker == writer:
            return None  # Terminate conversation once document is compiled
            
        return None

    # 4. Group Chat Scaffolding
    groupchat = GroupChat(
        agents=[user_proxy, analyst, architect, auditor, writer],
        messages=[],
        max_round=12,
        speaker_selection_method=custom_speaker_selection_func
    )

    manager = GroupChatManager(groupchat=groupchat, llm_config=llm_config)

    # 5. Define streaming helper and register reply callback to intercept agent replies
    def stream_message_to_queue(sender_name: str, content: str):
        if not token_queue:
            return
        
        # Display the speaking agent with a markdown format
        name_display = sender_name.replace("_", " ")
        header = f"\n\n🤖 **[{name_display}]**:\n"
        for char in header:
            token_queue.put(char)
            
        # Stream the content in small chunks to simulate live typing
        chunk_size = 10
        for i in range(0, len(content), chunk_size):
            chunk = content[i:i+chunk_size]
            token_queue.put(chunk)
            time.sleep(0.005)

    if token_queue:
        def sse_stream_reply(recipient, messages, sender, config):
            if messages:
                last_msg = messages[-1]
                sender_name = last_msg.get("name") or sender.name
                content = last_msg.get("content", "")
                
                # Exclude User Proxy messages from being streamed back to UI
                if sender_name != "User_Proxy" and content:
                    status_map = {
                        "Requirements_Analyst": "analyzing",
                        "Lead_Technical_Architect": "designing",
                        "Senior_Quality_Auditor": "auditing",
                        "Senior_Spec_Writer": "compiling"
                    }
                    if sender_name in status_map:
                        token_queue.put({"status": status_map[sender_name]})
                    stream_message_to_queue(sender_name, content)
            return False, None  # Continue to other reply handlers

        manager.register_reply(
            trigger=autogen.Agent,
            reply_func=sse_stream_reply,
            position=0
        )

    # 6. Initiate conversation
    user_proxy.initiate_chat(
        manager,
        message=f"Start technical specification design for the project. Prompt: {initial_prompt}"
    )

    # 7. Extract compiled spec output from final agent message
    final_output = ""
    for msg in reversed(groupchat.messages):
        if msg["name"] == "Senior_Spec_Writer":
            final_output = msg["content"]
            break
            
    return final_output

