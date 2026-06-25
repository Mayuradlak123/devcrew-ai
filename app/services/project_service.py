import os
import logging
from typing import List, Optional
from app.config import postgres_manager
from app.db.models import Project, GeneratedFile, ProjectTask, ReviewReport, ChatMessage
from app.utils.circuit_breaker import db_circuit_breaker

logger = logging.getLogger("agent_system")

class ProjectService:
    @staticmethod
    @db_circuit_breaker
    def create_project(name: str, prompt: str) -> Optional[Project]:
        try:
            with postgres_manager.get_session() as db:
                if db:
                    project = Project(
                        name=name,
                        prompt=prompt,
                        status="PENDING",
                        output_path="",
                        logs=""
                    )
                    db.add(project)
                    db.commit()
                    db.refresh(project)
                    return project
        except Exception as e:
            logger.error(f"Failed to create project record: {e}", exc_info=True)
            return None
        except Exception as e:
            logger.error(f"Failed to create project record: {e}", exc_info=True)
            return None

    @staticmethod
    @db_circuit_breaker
    def get_project_details(project_id: str) -> Optional[dict]:
        try:
            with postgres_manager.get_session() as db:
                if not db:
                    return None
                    
                project = db.query(Project).filter(Project.id == project_id).first()
                if not project:
                    return None
                
                # Load associations before session closes
                tasks = [
                    {"phase": t.phase, "title": t.title, "description": t.description, "status": t.status, "order": t.order}
                    for t in sorted(project.tasks, key=lambda x: x.order)
                ]
                files = [
                    {
                        "id": f.id,
                        "path": f.path,
                        "content": f.content,
                        "file_type": f.file_type,
                        "created_at": f.created_at.isoformat() if f.created_at else ""
                    }
                    for f in sorted(project.files, key=lambda x: x.created_at)
                ]
                reviews = [
                    {"score": r.score, "feedback": r.feedback, "issues": r.issues}
                    for r in project.reviews
                ]
                messages = [
                    {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at.isoformat() if m.created_at else ""}
                    for m in project.messages
                ]
                
                return {
                    "id": project.id,
                    "name": project.name,
                    "prompt": project.prompt,
                    "status": project.status,
                    "output_path": project.output_path,
                    "logs": project.logs,
                    "created_at": project.created_at.isoformat() if project.created_at else "",
                    "tasks": tasks,
                    "files": files,
                    "reviews": reviews,
                    "messages": messages
                }
        except Exception as e:
            logger.error(f"Error fetching project detail dict: {e}")
            return None

    @staticmethod
    @db_circuit_breaker
    def get_all_projects() -> List[dict]:
        try:
            with postgres_manager.get_session() as db:
                if not db:
                    return []
                projects = db.query(Project).order_by(Project.created_at.desc()).all()
                return [
                    {
                        "id": p.id,
                        "name": p.name,
                        "prompt": p.prompt,
                        "status": p.status,
                        "created_at": p.created_at.isoformat() if p.created_at else ""
                    }
                    for p in projects
                ]
        except Exception as e:
            logger.error(f"Error fetching projects: {e}")
            return []

    @staticmethod
    @db_circuit_breaker
    def get_file_content(project_id: str, file_id: str) -> Optional[dict]:
        try:
            with postgres_manager.get_session() as db:
                if not db:
                    return None
                file = db.query(GeneratedFile).filter(
                    GeneratedFile.project_id == project_id,
                    GeneratedFile.id == file_id
                ).first()
                if file:
                    return {
                        "path": file.path,
                        "content": file.content,
                        "file_type": file.file_type
                    }
            return None
        except Exception as e:
            logger.error(f"Error fetching file content: {e}")
            return None



    @staticmethod
    @db_circuit_breaker
    def get_project_messages(project_id: str) -> List[dict]:
        try:
            with postgres_manager.get_session() as db:
                if not db:
                    return []
                messages = db.query(ChatMessage).filter(ChatMessage.project_id == project_id).order_by(ChatMessage.created_at).all()
                return [
                    {"role": m.role, "content": m.content}
                    for m in messages
                ]
        except Exception as e:
            logger.error(f"Error loading project messages: {e}")
            return []

    @staticmethod
    @db_circuit_breaker
    def save_message(project_id: str, role: str, content: str):
        try:
            with postgres_manager.get_session() as db:
                if db:
                    msg = ChatMessage(
                        project_id=project_id,
                        role=role,
                        content=content
                    )
                    db.add(msg)
                    db.commit()
        except Exception as e:
            logger.error(f"Error saving chat message: {e}")
