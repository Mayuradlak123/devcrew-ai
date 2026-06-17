import importlib
from .logger import logger
from .settings import settings
from .postgres_config import postgres_manager

_chroma_client = None
_redis_client = None
_async_redis_client = None

def __getattr__(name):
    global _chroma_client, _redis_client, _async_redis_client
    
    if name == "chroma_client":
        if _chroma_client is None:
            from .chroma_config import chroma_client
            _chroma_client = chroma_client
        return _chroma_client
        
    if name == "redis_client":
        if _redis_client is None:
            from .redis_config import redis_client
            _redis_client = redis_client
        return _redis_client
        
    if name == "async_redis_client":
        if _async_redis_client is None:
            from .redis_config import async_redis_client
            _async_redis_client = async_redis_client
        return _async_redis_client
        
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

def __dir__():
    return sorted(globals().keys() | {
        "chroma_client", "redis_client", "async_redis_client"
    })
