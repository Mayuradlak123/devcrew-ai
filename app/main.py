import os
import logging
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from langchain_core.globals import set_llm_cache
from app.config import settings, postgres_manager, chroma_client, redis_client
from app.routes.project_routes import router as project_router
from app.workflows.langgraph_workflow import init_postgres_checkpointer
from app.utils.cache_manager import HybridLLMCache

logger = logging.getLogger("agent_system")

# Create database tables and open connection pool
try:
    logger.info("Initializing remote database connection and schema...")
    postgres_manager.connect()
except Exception as e:
    logger.error(f"Failed to auto-create database tables: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Application starting up...",
        extra={"env": settings.ENV, "debug": settings.DEBUG}
    )
    # Validate Chroma client
    if chroma_client:
        try:
            chroma_client.heartbeat()
            logger.info("ChromaDB Remote connection heartbeat verified.")
        except Exception as e:
            logger.error(f"ChromaDB connection validation failed: {e}")
    else:
        logger.warning("ChromaDB client is unavailable.")
        
    # Initialize Postgres checkpointer tables
    init_postgres_checkpointer()
    
    # Initialize global Hybrid LLM Cache (Redis exact match + Chroma semantic cache)
    try:
        logger.info("Initializing Hybrid LLM Cache (Redis + Chroma Semantic)...")
        cache = HybridLLMCache(redis_client, chroma_client, threshold=0.35)
        set_llm_cache(cache)
        logger.info("Hybrid LLM Cache configured successfully.")
    except Exception as e:
        logger.error(f"Failed to configure Hybrid LLM Cache: {e}")
    
    yield

app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered multi-agent software engineering simulation platform.",
    version="0.1.0",
    lifespan=lifespan
)

# Register routes
app.include_router(project_router)

if __name__ == "__main__":
    logger.info(f"Running server locally at http://{settings.HOST}:{settings.PORT}")
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )



