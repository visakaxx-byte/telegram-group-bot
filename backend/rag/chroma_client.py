"""
ChromaDB client wrapper for vector storage and retrieval.
Uses Doubao embedding API (VikingDB native or OpenAI-compatible) with keyword fallback.
"""
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.utils import embedding_functions
from chromadb import EmbeddingFunction, Documents, Embeddings
from loguru import logger
import re
import requests


class DoubaoEmbeddingFunction(EmbeddingFunction):
    """
    ChromaDB embedding function for Doubao embedding models.
    Uses Volcengine Ark SDK for multimodal embedding models.
    """

    def __init__(self, api_key: str, base_url: str, model: str, batch_size: int = 10):
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.batch_size = batch_size

        # Initialize Volcengine Ark client
        try:
            from volcenginesdkarkruntime import Ark
            self.client = Ark(api_key=api_key)
            logger.info(f"Using Volcengine Ark SDK for model: {model}")
        except ImportError:
            logger.error("volcengine-python-sdk not installed. Install with: pip install volcengine-python-sdk[ark]")
            raise

    def _embed(self, texts: List[str]) -> List[List[float]]:
        """Embed texts using Volcengine Ark multimodal embeddings API.

        Note: The multimodal API returns one embedding per request, not per input item.
        Multiple inputs are combined into a single embedding.
        So we need to send one request per text.
        """
        all_embeddings = []

        for text in texts:
            try:
                # Use multimodal embeddings API via HTTP request
                # Convert text to multimodal input format
                multimodal_input = [{"type": "text", "text": text}]

                url = f"{self.base_url}/embeddings/multimodal"
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": self.model,
                    "input": multimodal_input,
                    "encoding_format": "float"
                }

                response = requests.post(url, json=payload, headers=headers, timeout=30)
                response.raise_for_status()
                result = response.json()

                # The response has a single "data" object with "embedding" field
                if "data" in result and "embedding" in result["data"]:
                    all_embeddings.append(result["data"]["embedding"])
                else:
                    logger.error(f"Unexpected response structure: {result}")
                    raise ValueError(f"Invalid response structure from embeddings API")
            except Exception as e:
                logger.error(f"Error calling Ark embeddings API for text: {e}")
                raise

        return all_embeddings

    def __call__(self, input: Documents) -> Embeddings:
        return self._embed(list(input))

    def embed_query(self, text: str) -> List[float]:
        return self._embed([text])[0]


# Keep old class for backward compatibility
class OpenAICompatibleEmbeddingFunction(DoubaoEmbeddingFunction):
    """Deprecated: Use DoubaoEmbeddingFunction instead."""
    pass


class ChromaClient:
    """
    Wrapper for ChromaDB client with persistent storage.

    Manages document storage and similarity search using embeddings.
    Falls back to keyword-based retrieval when embeddings are unavailable.
    """

    def __init__(
        self,
        persist_directory: str,
        openai_api_key: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
        embedding_model: Optional[str] = None,
        force_keyword_mode: bool = False
    ):
        """
        Initialize ChromaDB client.

        Args:
            persist_directory: Path to persist ChromaDB data
            openai_api_key: API key for embeddings
            embedding_base_url: Base URL for embeddings API (e.g., Doubao, MiniMax)
            embedding_model: Model name for embeddings
            force_keyword_mode: If True, skip embedding setup entirely and use keyword-only mode
        """
        self.persist_directory = persist_directory
        self._use_embeddings = False
        self._embedding_fn: Optional[DoubaoEmbeddingFunction] = None
        self._documents_cache: List[Dict[str, Any]] = []

        # Initialize ChromaDB client with persistent storage
        self.client = chromadb.PersistentClient(path=persist_directory)

        self.embedding_function = None

        if force_keyword_mode:
            logger.info("Forcing keyword-only mode (no embeddings)")
        elif openai_api_key and embedding_base_url and embedding_model:
            try:
                self._embedding_fn = DoubaoEmbeddingFunction(
                    api_key=openai_api_key,
                    base_url=embedding_base_url,
                    model=embedding_model
                )
                self.embedding_function = self._embedding_fn
                self._use_embeddings = True
                logger.info(f"Using embeddings: {embedding_model} at {embedding_base_url}")
            except Exception as e:
                logger.warning(f"Failed to setup embeddings: {e}")

        # Get or create collection with migration handling
        if self._use_embeddings:
            collection_name = "knowledge_base"
            try:
                # Try to get existing collection first
                try:
                    self.collection = self.client.get_collection(
                        name=collection_name,
                        embedding_function=self.embedding_function
                    )
                    logger.info(f"ChromaDB loaded existing collection: {collection_name} (embeddings: True)")
                except KeyError as ke:
                    # Schema migration issue from 0.4.22 to 0.5.23
                    logger.warning(f"Collection {collection_name} has incompatible schema (likely from ChromaDB 0.4.x): {ke}")
                    logger.info(f"Deleting old collection {collection_name} and creating new one...")
                    try:
                        self.client.delete_collection(name=collection_name)
                        logger.info(f"Deleted old collection: {collection_name}")
                    except Exception as del_err:
                        logger.warning(f"Could not delete old collection: {del_err}")
                    # Create new collection with fresh schema - wrap in try/catch for KeyError during creation
                    try:
                        self.collection = self.client.create_collection(
                            name=collection_name,
                            embedding_function=self.embedding_function,
                            metadata={"description": "Knowledge base for merchant outreach"}
                        )
                        logger.info(f"ChromaDB created new collection: {collection_name} (embeddings: True)")
                    except KeyError:
                        # create_collection also checks existing collections, delete all and retry
                        logger.warning("KeyError during create_collection, deleting all collections and retrying...")
                        try:
                            for coll in self.client.list_collections():
                                self.client.delete_collection(name=coll.name)
                        except:
                            pass
                        self.collection = self.client.create_collection(
                            name=collection_name,
                            embedding_function=self.embedding_function,
                            metadata={"description": "Knowledge base for merchant outreach"}
                        )
                        logger.info(f"ChromaDB created new collection after cleanup: {collection_name} (embeddings: True)")
                except Exception as e:
                    # Collection doesn't exist, create it
                    logger.info(f"Collection {collection_name} not found, creating new one...")
                    self.collection = self.client.create_collection(
                        name=collection_name,
                        embedding_function=self.embedding_function,
                        metadata={"description": "Knowledge base for merchant outreach"}
                    )
                    logger.info(f"ChromaDB created new collection: {collection_name} (embeddings: True)")
            except Exception as e:
                logger.warning(f"Failed to setup collection with embeddings: {e}")
                self._use_embeddings = False

        if not self._use_embeddings:
            collection_name = "knowledge_base_no_embed"
            try:
                self.collection = self.client.get_collection(name=collection_name)
                logger.info(f"ChromaDB loaded existing collection: {collection_name} (keyword-only mode)")
            except KeyError as ke:
                # Schema migration issue from 0.4.22 to 0.5.23
                logger.warning(f"Collection {collection_name} has incompatible schema (likely from ChromaDB 0.4.x): {ke}")
                logger.info(f"Deleting old collection {collection_name} and creating new one...")
                try:
                    self.client.delete_collection(name=collection_name)
                    logger.info(f"Deleted old collection: {collection_name}")
                except Exception as del_err:
                    logger.warning(f"Could not delete old collection: {del_err}")
                # Create new collection - wrap in try/catch for KeyError during creation
                try:
                    self.collection = self.client.create_collection(
                        name=collection_name,
                        metadata={"description": "Knowledge base without embeddings"}
                    )
                    logger.info(f"ChromaDB created new collection: {collection_name} (keyword-only mode)")
                except KeyError:
                    # create_collection also checks existing collections, delete and retry
                    logger.warning("KeyError during create_collection, deleting all collections and retrying...")
                    try:
                        for coll in self.client.list_collections():
                            self.client.delete_collection(name=coll.name)
                    except:
                        pass
                    self.collection = self.client.create_collection(
                        name=collection_name,
                        metadata={"description": "Knowledge base without embeddings"}
                    )
                    logger.info(f"ChromaDB created new collection after cleanup: {collection_name} (keyword-only mode)")
            except Exception as e:
                logger.warning(f"Failed to load existing collection: {e}")
                # Try to delete old collection if it exists with schema issues
                try:
                    self.client.delete_collection(name=collection_name)
                    logger.info("Deleted old collection with schema issues")
                except:
                    pass
                # Create new collection
                self.collection = self.client.create_collection(
                    name=collection_name,
                    metadata={"description": "Knowledge base without embeddings"}
                )
                logger.info(f"ChromaDB created new collection: {collection_name} (keyword-only mode)")

    def add_documents(self, docs: List[Dict[str, Any]]) -> None:
        """
        Add documents to the collection.

        Args:
            docs: List of documents with 'id', 'text', and optional 'metadata'
        """
        if not docs:
            logger.warning("No documents to add")
            return

        # Always cache documents for keyword retrieval fallback
        self._documents_cache.extend(docs)

        try:
            if self._use_embeddings:
                ids = [doc["id"] for doc in docs]
                documents = [doc["text"] for doc in docs]
                metadatas = [doc.get("metadata", {}) for doc in docs]
                self.collection.add(
                    ids=ids,
                    documents=documents,
                    metadatas=metadatas
                )
                logger.info(f"Added {len(docs)} documents to ChromaDB")
            else:
                # Keyword-only mode: pass dummy embeddings to prevent ChromaDB
                # from triggering its default ONNX embedding download
                ids = [doc["id"] for doc in docs]
                documents = [doc["text"] for doc in docs]
                metadatas = [doc.get("metadata", {}) for doc in docs]
                dummy_embeddings = [[0.0] * 384 for _ in docs]
                self.collection.add(
                    ids=ids,
                    documents=documents,
                    metadatas=metadatas,
                    embeddings=dummy_embeddings
                )
                logger.info(f"Added {len(docs)} documents to ChromaDB (keyword-only mode)")
        except Exception as e:
            logger.warning(f"Error adding documents with embeddings: {e}")
            logger.warning("Falling back to no-embeddings mode")
            self._use_embeddings = False
            # Recreate collection without embeddings
            try:
                self.client.delete_collection("knowledge_base")
            except:
                pass
            self.collection = self.client.get_or_create_collection(
                name="knowledge_base_no_embed",
                metadata={"description": "Knowledge base without embeddings"}
            )
            # Retry adding documents (batch to avoid triggering ONNX download)
            ids = [doc["id"] for doc in docs]
            documents = [doc["text"] for doc in docs]
            metadatas = [doc.get("metadata", {}) for doc in docs]
            self.collection.add(ids=ids, documents=documents, metadatas=metadatas)
            logger.info(f"Added {len(docs)} documents to ChromaDB (no embeddings)")

    def query(
        self,
        text: str,
        n_results: int = 3,
        where: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Query similar documents from the collection.

        Falls back to keyword-based search if vector search fails.
        """
        try:
            if self._use_embeddings and self._embedding_fn:
                query_embedding = self._embedding_fn.embed_query(text)
                results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=n_results,
                    where=where
                )

                if results.get("ids") and len(results["ids"][0]) > 0:
                    logger.debug(f"Vector query returned {len(results['ids'][0])} results")
                    return results

            # Fallback to keyword search
            logger.info("Falling back to keyword search")
            return self._keyword_search(text, n_results, where)

        except Exception as e:
            logger.error(f"Error querying documents: {e}")
            return self._keyword_search(text, n_results, where)

    def _keyword_search(
        self,
        query: str,
        n_results: int = 3,
        where: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Simple keyword-based search as fallback.
        """
        # Get all documents
        try:
            all_docs = self.collection.get()
        except Exception:
            # If collection is empty, use cache
            all_docs = {"ids": [], "documents": [], "metadatas": []}

        # Handle case where collection.get() returns None for documents
        if all_docs.get("documents") is None:
            all_docs["documents"] = []
        if all_docs.get("metadatas") is None:
            all_docs["metadatas"] = []

        if not all_docs["ids"]:
            # Use cache if collection is empty
            all_docs = {
                "ids": [doc["id"] for doc in self._documents_cache],
                "documents": [doc["text"] for doc in self._documents_cache],
                "metadatas": [doc.get("metadata", {}) for doc in self._documents_cache]
            }

        # Score documents by keyword overlap (Chinese + English + Russian)
        def _extract_keywords(text):
            """Extract keywords: Chinese chars individually + English words + Russian words."""
            text_lower = text.lower()
            chinese = set(c for c in text_lower if '\u4e00' <= c <= '\u9fff')
            # Russian/Cyrillic characters (U+0400 to U+04FF)
            russian = set(c for c in text_lower if '\u0400' <= c <= '\u04ff')
            english = set(re.findall(r'[a-z]+', text_lower))
            return chinese | russian | english

        query_words = _extract_keywords(query)
        scored = []

        for i, doc_text in enumerate(all_docs["documents"]):
            if not doc_text:
                continue

            doc_words = _extract_keywords(doc_text)
            # Count matching keywords
            matches = len(query_words & doc_words)
            if matches > 0:
                score = matches / max(len(query_words), 1)
                scored.append({
                    "id": all_docs["ids"][i] if i < len(all_docs["ids"]) else f"doc_{i}",
                    "text": doc_text,
                    "metadata": all_docs["metadatas"][i] if i < len(all_docs["metadatas"]) else {},
                    "score": score
                })

        # Sort by score descending
        scored.sort(key=lambda x: x["score"], reverse=True)
        scored = scored[:n_results]

        # Format as ChromaDB result format
        result = {
            "ids": [[s["id"] for s in scored]],
            "documents": [[s["text"] for s in scored]],
            "metadatas": [[s["metadata"] for s in scored]],
            "distances": [[1 - s["score"] for s in scored]]  # Lower is better
        }

        logger.info(f"Keyword search returned {len(scored)} results")
        return result

    def delete_collection(self) -> None:
        """Delete the collection."""
        try:
            self.client.delete_collection(name="knowledge_base")
            self.client.delete_collection(name="knowledge_base_no_embed")
            self._documents_cache = []
            logger.info("Deleted knowledge_base collection(s)")
        except Exception as e:
            logger.error(f"Error deleting collection: {e}")

    def count(self) -> int:
        """Get the number of documents in the collection."""
        try:
            return self.collection.count()
        except Exception:
            return len(self._documents_cache)

    def get_all_documents(self) -> Dict[str, Any]:
        """Get all documents from the collection."""
        try:
            return self.collection.get()
        except Exception as e:
            logger.error(f"Error getting all documents: {e}")
            return {"ids": [], "documents": [], "metadatas": []}
