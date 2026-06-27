import base64
import hashlib
import logging
import pickle
from typing import Any, List, Optional
from langchain_core.caches import BaseCache

logger = logging.getLogger("agent_system")

class CustomRedisCache(BaseCache):
    """Exact-match caching layer backed by Redis, string-safe for decode_responses=True."""
    def __init__(self, redis_client):
        self.redis = redis_client

    def _get_key(self, prompt: str, llm_string: str) -> str:
        hash_input = f"{prompt}::{llm_string}".encode("utf-8")
        return f"llm_cache:{hashlib.md5(hash_input).hexdigest()}"

    def lookup(self, prompt: str, llm_string: str) -> Optional[List[Any]]:
        if not self.redis:
            return None
        key = self._get_key(prompt, llm_string)
        try:
            cached_data = self.redis.get(key)
            if cached_data:
                # Deserialize base64 pickled generation value
                return_val = pickle.loads(base64.b64decode(cached_data.encode("ascii")))
                return return_val
        except Exception as e:
            logger.error(f"Error in CustomRedisCache lookup: {e}")
        return None

    def update(self, prompt: str, llm_string: str, return_val: List[Any]) -> None:
        if not self.redis:
            return
        key = self._get_key(prompt, llm_string)
        try:
            # Serialize generation value to base64 string
            serialized_response = base64.b64encode(pickle.dumps(return_val)).decode("ascii")
            self.redis.set(key, serialized_response, ex=86400 * 7) # Cache for 7 days
        except Exception as e:
            logger.error(f"Error in CustomRedisCache update: {e}")

    def clear(self, **kwargs: Any) -> None:
        if not self.redis:
            return
        try:
            keys = self.redis.keys("llm_cache:*")
            if keys:
                self.redis.delete(*keys)
                logger.info("CustomRedisCache cleared successfully.")
        except Exception as e:
            logger.error(f"Error clearing CustomRedisCache: {e}")


class ChromaSemanticCache(BaseCache):
    """Vector similarity semantic caching layer using a remote ChromaDB server."""
    def __init__(self, chroma_client, threshold: float = 0.35):
        self.chroma = chroma_client
        self.threshold = threshold
        self.collection = None
        if self.chroma:
            try:
                self.collection = self.chroma.get_or_create_collection("llm_semantic_cache")
            except Exception as e:
                logger.error(f"Failed to initialize Chroma semantic cache collection: {e}")

    def lookup(self, prompt: str, llm_string: str) -> Optional[List[Any]]:
        if not self.collection:
            return None
        try:
            results = self.collection.query(
                query_texts=[prompt],
                n_results=1,
                where={"llm_string": llm_string}
            )
            if not results or not results["distances"] or not results["distances"][0]:
                return None
            
            distance = results["distances"][0][0]
            if distance <= self.threshold:
                metadata = results["metadatas"][0][0]
                serialized_response = metadata["response"]
                return_val = pickle.loads(base64.b64decode(serialized_response.encode("ascii")))
                logger.info(f"ChromaSemanticCache hit! Distance: {distance:.4f} (threshold: {self.threshold})")
                return return_val
        except Exception as e:
            logger.error(f"Error in ChromaSemanticCache lookup: {e}")
        return None

    def update(self, prompt: str, llm_string: str, return_val: List[Any]) -> None:
        if not self.collection:
            return
        try:
            serialized_response = base64.b64encode(pickle.dumps(return_val)).decode("ascii")
            prompt_id = hashlib.md5(f"{prompt}::{llm_string}".encode("utf-8")).hexdigest()
            
            self.collection.upsert(
                ids=[prompt_id],
                documents=[prompt],
                metadatas=[{"llm_string": llm_string, "response": serialized_response}]
            )
        except Exception as e:
            logger.error(f"Error in ChromaSemanticCache update: {e}")

    def clear(self, **kwargs: Any) -> None:
        if self.chroma:
            try:
                self.chroma.delete_collection("llm_semantic_cache")
                self.collection = self.chroma.get_or_create_collection("llm_semantic_cache")
                logger.info("ChromaSemanticCache cleared successfully.")
            except Exception as e:
                logger.error(f"Error clearing ChromaSemanticCache: {e}")


class HybridLLMCache(BaseCache):
    """Two-tier caching framework combining Redis (exact-match) and Chroma (semantic similarity)."""
    def __init__(self, redis_client, chroma_client, threshold: float = 0.35):
        self.redis_cache = CustomRedisCache(redis_client) if redis_client else None
        self.chroma_cache = ChromaSemanticCache(chroma_client, threshold) if chroma_client else None

    def lookup(self, prompt: str, llm_string: str) -> Optional[List[Any]]:
        # Tier 1: Exact Match (Redis)
        if self.redis_cache:
            res = self.redis_cache.lookup(prompt, llm_string)
            if res:
                return res

        # Tier 2: Semantic Match (ChromaDB)
        if self.chroma_cache:
            res = self.chroma_cache.lookup(prompt, llm_string)
            if res:
                # Update Tier 1 so subsequent exact queries bypass Tier 2 vector search
                if self.redis_cache:
                    self.redis_cache.update(prompt, llm_string, res)
                return res
        return None

    def update(self, prompt: str, llm_string: str, return_val: List[Any]) -> None:
        if self.redis_cache:
            self.redis_cache.update(prompt, llm_string, return_val)
        if self.chroma_cache:
            self.chroma_cache.update(prompt, llm_string, return_val)

    def clear(self, **kwargs: Any) -> None:
        if self.redis_cache:
            self.redis_cache.clear(**kwargs)
        if self.chroma_cache:
            self.chroma_cache.clear(**kwargs)
