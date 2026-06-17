import os
import logging
import datetime
import json
import traceback
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, StreamingResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from app.config import settings, postgres_manager
from app.db.models import Project, GeneratedFile
from app.services.project_service import ProjectService

logger = logging.getLogger("agent_system")
router = APIRouter()

# Set up template path
TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
templates = Jinja2Templates(directory=TEMPLATE_DIR)

class ProjectCreateRequest(BaseModel):
    name: str
    prompt: str

@router.get("/", response_class=HTMLResponse)
def index_page(request: Request):
    """
    Renders the beautiful glassmorphic dark-mode dashboard page.
    """
    projects = ProjectService.get_all_projects()
    return templates.TemplateResponse(
        "index.html", 
        {"request": request, "projects": projects, "app_name": settings.APP_NAME}
    )

@router.post("/api/projects")
def create_project_endpoint(payload: ProjectCreateRequest):
    """
    API endpoint to create a chat session (project) and initialize an empty README.md.
    """
    if not payload.name or not payload.prompt:
        raise HTTPException(status_code=400, detail="Name and Prompt are required fields.")
        
    project = ProjectService.create_project(name=payload.name, prompt=payload.prompt)
    if not project:
        raise HTTPException(status_code=500, detail="Failed to create project database record.")
        
    # Initialize empty README.md file in DB only
    try:
        initial_content = f"# {project.name}\n\nTechnical specification document initialized with prompt:\n> {project.prompt}\n"
            
        with postgres_manager.get_session() as db:
            if db:
                new_file = GeneratedFile(
                    project_id=project.id,
                    path="README.md",
                    content=initial_content,
                    file_type="documentation"
                )
                db.add(new_file)
                db.commit()
    except Exception as e:
        logger.error(f"Error initializing README.md for new project: {e}")
        
    return {"status": "success", "project_id": project.id, "message": "Project session created."}

@router.get("/api/projects")
def list_projects_endpoint():
    """
    API endpoint listing all projects.
    """
    return ProjectService.get_all_projects()

@router.get("/api/projects/{project_id}")
def get_project_endpoint(project_id: str):
    """
    API endpoint fetching complete status, logs, tasks, files, and review reports for a project.
    """
    details = ProjectService.get_project_details(project_id)
    if not details:
        raise HTTPException(status_code=404, detail="Project not found.")
    return details

@router.get("/api/projects/{project_id}/files/{file_id}")
def get_file_content_endpoint(project_id: str, file_id: str):
    """
    API endpoint returning specific generated file details and contents.
    """
    content = ProjectService.get_file_content(project_id, file_id)
    if not content:
        raise HTTPException(status_code=404, detail="File content not found.")
    return content

@router.get("/api/projects/{project_id}/download")
def download_project_endpoint(project_id: str):
    """
    API endpoint returning generated technical specifications README.md directly from DB.
    """
    content = None
    try:
        with postgres_manager.get_session() as db:
            if db:
                file_record = db.query(GeneratedFile).filter(
                    GeneratedFile.project_id == project_id,
                    GeneratedFile.path == "README.md"
                ).first()
                if file_record:
                    content = file_record.content
    except Exception as e:
        logger.error(f"Error reading README from DB: {e}")
        
    if content is None:
        raise HTTPException(status_code=404, detail="Technical specification README.md could not be found.")
        
    details = ProjectService.get_project_details(project_id)
    filename = f"{details['name'].replace(' ', '_').lower()}_README.md" if details else "README.md"
    
    return Response(
        content=content,
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/api/projects/{project_id}/chat/stream")
def stream_chat_endpoint(project_id: str, message: str):
    """
    SSE endpoint to stream Groq chat response and update the README.md specification.
    """
    if not message.strip():
        raise HTTPException(status_code=400, detail="Message is empty.")

    # Load project details to verify existence and get path
    details = ProjectService.get_project_details(project_id)
    if not details:
        raise HTTPException(status_code=404, detail="Project not found.")

    def event_generator():
        try:
            # 1. Initialize LangChain ChatGroq client
            api_key = settings.GROQ_API_KEY
            if not api_key:
                yield f"data: {json.dumps({'error': 'GROQ_API_KEY is not configured.'})}\n\n"
                return

            chat = ChatGroq(
                model="llama-3.3-70b-versatile",
                groq_api_key=api_key,
                temperature=0.2
            )

            # 2. Get chat history from DB
            history = ProjectService.get_project_messages(project_id)

            # 3. Build message list for Groq API call
            system_prompt = (
                "You are an expert AI Technical Architect and Developer Assistant.\n"
                "The user is asking questions or adding requirements for their system. Your job is to answer their query clearly, provide architecture suggestions, database design, API design, setup instructions, or code fragments.\n"
                "Write your reply in clean, well-formatted Markdown blocks. Every technical specification you provide should be structured so that it can be appended to the technical README.md file directly."
            )

            lc_messages = [SystemMessage(content=system_prompt)]
            for h in history:
                if h["role"] == "user":
                    lc_messages.append(HumanMessage(content=h["content"]))
                else:
                    lc_messages.append(AIMessage(content=h["content"]))
            lc_messages.append(HumanMessage(content=message))

            # 4. Request streaming completion from Groq using ChatGroq
            stream = chat.stream(lc_messages)

            full_reply = ""
            for chunk in stream:
                text = chunk.content
                if text:
                    full_reply += text
                    yield f"data: {json.dumps({'chunk': text})}\n\n"

            # 5. Save the User message and the full Assistant reply in the DB
            ProjectService.save_message(project_id, "user", message)
            ProjectService.save_message(project_id, "assistant", full_reply)

            # 6. Format the appended block nicely
            appended_block = f"\n\n## Update ({datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC)\n\n{full_reply}\n"

            # 7. Update GeneratedFile record in DB
            try:
                with postgres_manager.get_session() as db:
                    if db:
                        file_record = db.query(GeneratedFile).filter(
                            GeneratedFile.project_id == project_id,
                            GeneratedFile.path == "README.md"
                        ).first()
                        if file_record:
                            file_record.content = (file_record.content or "") + appended_block
                            db.commit()
            except Exception as db_err:
                logger.error(f"Error updating README file content in DB: {db_err}")

            # Send done signal
            yield "data: {\"done\": true}\n\n"

        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Error in chat streaming: {e}\n{tb}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.delete("/api/projects/{project_id}")
def delete_project_endpoint(project_id: str):
    """
    API endpoint to delete a chat session (project) and all cascading records from the database.
    """
    try:
        with postgres_manager.get_session() as db:
            if db:
                project = db.query(Project).filter(Project.id == project_id).first()
                if not project:
                    raise HTTPException(status_code=404, detail="Project not found.")
                db.delete(project)
                db.commit()
                return {"status": "success", "message": "Project session deleted."}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting project {project_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

