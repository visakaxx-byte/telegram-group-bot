"""
Vector retriever for knowledge base queries.
"""
from typing import List, Dict, Any, Optional
from loguru import logger
from .chroma_client import ChromaClient


class Retriever:
    """
    Retrieves relevant documents from the knowledge base.

    Uses ChromaDB for similarity search with configurable filtering.
    """

    def __init__(self, chroma_client: ChromaClient, similarity_threshold: float = 0.3):
        """
        Initialize retriever.

        Args:
            chroma_client: ChromaDB client instance
            similarity_threshold: Minimum similarity score (0-1).
                With cosine distance (0~2), similarity = 1 - distance/2.
                Doubao embeddings typically return distances 0.7~1.4 for relevant docs,
                so threshold=0.3 (distance ≤ 1.4) is appropriate.
        """
        self.chroma_client = chroma_client
        self.similarity_threshold = similarity_threshold
        logger.info(f"Retriever initialized with threshold: {similarity_threshold}")

    def retrieve(
        self,
        query: str,
        doc_type: Optional[str] = None,
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant documents based on query.

        Args:
            query: Query text
            doc_type: Optional document type filter (e.g., "greeting", "objection")
            top_k: Number of documents to retrieve

        Returns:
            List of relevant documents with metadata and scores
            Example: [
                {
                    "id": "doc1",
                    "text": "Document content",
                    "metadata": {"type": "greeting"},
                    "score": 0.85
                }
            ]
        """
        # Build metadata filter
        where = {"type": doc_type} if doc_type else None

        try:
            # Query ChromaDB
            results = self.chroma_client.query(
                text=query,
                n_results=top_k,
                where=where
            )

            # Process results
            documents = []
            if results["ids"] and len(results["ids"][0]) > 0:
                for i in range(len(results["ids"][0])):
                    # Convert distance to similarity score (1 - normalized distance)
                    # ChromaDB returns L2 distance, lower is better
                    distance = results["distances"][0][i]
                    # Normalize distance to similarity score (0-1)
                    # Assuming max distance of 2.0 for normalization
                    similarity = max(0, 1 - (distance / 2.0))

                    # Filter by similarity threshold
                    if similarity >= self.similarity_threshold:
                        doc = {
                            "id": results["ids"][0][i],
                            "text": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                            "score": round(similarity, 3)
                        }
                        documents.append(doc)

            logger.info(
                f"Retrieved {len(documents)} documents "
                f"(filtered from {len(results['ids'][0])} by threshold {self.similarity_threshold})"
            )

            return documents

        except Exception as e:
            logger.error(f"Error retrieving documents: {e}")
            raise

    def retrieve_by_type(self, doc_type: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieve documents by type without similarity search.

        Args:
            doc_type: Document type to filter
            limit: Maximum number of documents

        Returns:
            List of documents matching the type
        """
        try:
            # Get all documents and filter by type
            all_docs = self.chroma_client.get_all_documents()

            filtered_docs = []
            if all_docs["ids"]:
                for i, doc_id in enumerate(all_docs["ids"]):
                    metadata = all_docs["metadatas"][i] if all_docs["metadatas"] else {}
                    if metadata.get("type") == doc_type:
                        doc = {
                            "id": doc_id,
                            "text": all_docs["documents"][i],
                            "metadata": metadata,
                            "score": 1.0  # No similarity scoring
                        }
                        filtered_docs.append(doc)

                        if len(filtered_docs) >= limit:
                            break

            logger.info(f"Retrieved {len(filtered_docs)} documents of type '{doc_type}'")
            return filtered_docs

        except Exception as e:
            logger.error(f"Error retrieving documents by type: {e}")
            raise
