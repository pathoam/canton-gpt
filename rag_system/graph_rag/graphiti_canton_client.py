"""Canton-specific Graphiti client using the official graphiti-core library."""

import os
import asyncio
from typing import Dict, List, Optional, Any
from pathlib import Path
import json
from datetime import datetime

from graphiti_core import Graphiti
from graphiti_core.llm_client import LLMConfig, OpenAIClient  
from graphiti_core.embedder.openai import OpenAIEmbedder, OpenAIEmbedderConfig
from graphiti_core.cross_encoder.openai_reranker_client import OpenAIRerankerClient
from graphiti_core.driver.neo4j_driver import Neo4jDriver

class CantonGraphitiClient:
    """Canton-specific wrapper around Graphiti-core for building Canton knowledge graphs."""
    
    def __init__(
        self,
        neo4j_uri: str = "bolt://localhost:7687",
        neo4j_user: str = "neo4j", 
        neo4j_password: str = "canton-password",
        openrouter_api_key: Optional[str] = None,
        use_openrouter: bool = True
    ):
        """Initialize Canton Graphiti client."""
        
        self.neo4j_uri = neo4j_uri
        self.neo4j_user = neo4j_user
        self.neo4j_password = neo4j_password
        
        # Configure LLM client for OpenAI (Graphiti works best with OpenAI directly)
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if openai_api_key:
            llm_config = LLMConfig(
                model="gpt-4o-mini",
                small_model="gpt-4o-mini"
            )
            
            llm_client = OpenAIClient(config=llm_config)
            embedder = OpenAIEmbedder(
                config=OpenAIEmbedderConfig(
                    embedding_model="text-embedding-3-small",
                    embedding_dim=1536
                )
            )
            cross_encoder = OpenAIRerankerClient(config=llm_config)
            
        else:
            raise ValueError("OPENAI_API_KEY required for Graphiti integration")
        
        # Create Neo4j driver
        neo4j_driver = Neo4jDriver(
            uri=self.neo4j_uri,
            user=self.neo4j_user,
            password=self.neo4j_password,
            database="neo4j"  # Use default database
        )
        
        # Initialize Graphiti with Neo4j driver
        self.graphiti = Graphiti(
            graph_driver=neo4j_driver,
            llm_client=llm_client,
            embedder=embedder,
            cross_encoder=cross_encoder
        )
        
        print(f"✅ Graphiti initialized with Neo4j at {neo4j_uri}")
    
    async def initialize(self):
        """Initialize Graphiti database schema and indices."""
        try:
            await self.graphiti.build_indices_and_constraints()
            print("✅ Graphiti indices and constraints created")
        except Exception as e:
            print(f"⚠️  Index creation failed (may already exist): {e}")
    
    async def add_canton_episode(
        self, 
        content: str, 
        source_id: str, 
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Add a Canton document as an episode to the knowledge graph."""
        
        episode_data = {
            "content": content,
            "source_id": source_id,
            "timestamp": datetime.now().isoformat(),
            **(metadata or {})
        }
        
        try:
            # Add episode to Graphiti  
            await self.graphiti.add_episode(
                name=source_id,
                episode_body=content,
                source_description=f"Canton documentation: {metadata.get('title', source_id)}" if metadata else None,
                reference_time=datetime.now()
            )
            
            return {
                "success": True,
                "episode_id": source_id,
                "message": "Episode added successfully"
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "episode_id": source_id
            }
    
    async def search_canton_context(
        self, 
        query: str, 
        limit: int = 10,
        search_type: str = "hybrid"
    ) -> List[Dict[str, Any]]:
        """Search for Canton-related context using Graphiti's search capabilities."""
        
        try:
            # Use Graphiti's search functionality
            results = await self.graphiti.search(
                query=query,
                limit=limit
            )
            
            # Format results for our use case
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "content": result.content if hasattr(result, 'content') else str(result),
                    "score": result.score if hasattr(result, 'score') else 1.0,
                    "metadata": result.metadata if hasattr(result, 'metadata') else {},
                    "type": "episode"
                })
            
            return formatted_results
            
        except Exception as e:
            print(f"Search failed: {e}")
            return []
    
    async def get_entity_relationships(
        self, 
        entity_name: str, 
        depth: int = 2
    ) -> Dict[str, Any]:
        """Get relationships for a specific entity using Graphiti's graph traversal."""
        
        try:
            # Search for the entity first
            entity_results = await self.graphiti.search(
                query=entity_name,
                limit=1
            )
            
            if not entity_results:
                return {"entity": None, "relationships": [], "context": "Entity not found"}
            
            # Use Graphiti's search to find related entities
            related_results = await self.graphiti.search(
                query=f"entities related to {entity_name}",
                limit=10
            )
            
            # Build context summary
            context_parts = [f"Information about {entity_name}:"]
            
            if entity_results:
                main_content = entity_results[0].content if hasattr(entity_results[0], 'content') else str(entity_results[0])
                context_parts.append(main_content[:300] + "..." if len(main_content) > 300 else main_content)
            
            if related_results:
                context_parts.append("\nRelated information:")
                for result in related_results[:3]:
                    content = result.content if hasattr(result, 'content') else str(result)
                    context_parts.append(f"- {content[:100]}...")
            
            return {
                "entity": entity_name,
                "main_content": entity_results[0] if entity_results else None,
                "related_content": related_results,
                "context_summary": "\n".join(context_parts),
                "depth": depth
            }
            
        except Exception as e:
            return {
                "entity": entity_name,
                "error": str(e),
                "context_summary": f"Error retrieving context for {entity_name}: {e}"
            }
    
    async def build_canton_context_for_dspy(
        self, 
        content: str, 
        max_context_length: int = 2000
    ) -> str:
        """Build rich context for DSPy using Graphiti's knowledge graph."""
        
        # Extract key terms from the content
        key_terms = self._extract_canton_keywords(content)
        
        # Search for related context
        all_context = []
        
        for term in key_terms[:5]:  # Limit to avoid too much context
            context_results = await self.search_canton_context(
                query=term,
                limit=3,
                search_type="hybrid"
            )
            
            for result in context_results:
                if result.get('content'):
                    all_context.append(result['content'])
        
        # Combine and truncate context
        combined_context = "\n\n".join(all_context)
        
        if len(combined_context) > max_context_length:
            combined_context = combined_context[:max_context_length] + "..."
        
        # Format for DSPy
        if combined_context:
            formatted_context = f"""
KNOWLEDGE GRAPH CONTEXT:
{combined_context}

CURRENT CONTENT TO PROCESS:
{content}

Generate training examples that leverage both the knowledge graph context and the current content to create comprehensive, interconnected examples.
"""
        else:
            formatted_context = f"""
CURRENT CONTENT TO PROCESS:
{content}

No additional context found in knowledge graph.
"""
        
        return formatted_context
    
    def _extract_canton_keywords(self, content: str) -> List[str]:
        """Extract Canton-specific keywords from content."""
        
        canton_keywords = [
            "Canton", "Participant", "Domain", "Sequencer", "Mediator",
            "privacy", "consensus", "transaction", "ledger", "smart contract",
            "sub-transaction", "synchronization", "topology", "network",
            "Daml", "template", "workflow", "party", "contract",
            "distributed ledger", "blockchain", "fintech"
        ]
        
        content_lower = content.lower()
        found_keywords = []
        
        for keyword in canton_keywords:
            if keyword.lower() in content_lower:
                found_keywords.append(keyword)
        
        return found_keywords
    
    async def ingest_multiple_documents(
        self, 
        documents: List[Dict[str, Any]],
        batch_size: int = 5
    ) -> Dict[str, Any]:
        """Ingest multiple Canton documents efficiently."""
        
        results = {
            "successful": 0,
            "failed": 0,
            "total": len(documents),
            "errors": []
        }
        
        # Process in batches to avoid overwhelming the system
        for i in range(0, len(documents), batch_size):
            batch = documents[i:i + batch_size]
            
            # Process batch
            batch_tasks = []
            for doc in batch:
                task = self.add_canton_episode(
                    content=doc.get('content', ''),
                    source_id=doc.get('source_id', f'doc_{i}'),
                    metadata=doc.get('metadata', {})
                )
                batch_tasks.append(task)
            
            # Wait for batch to complete
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            # Process results
            for result in batch_results:
                if isinstance(result, Exception):
                    results["failed"] += 1
                    results["errors"].append(str(result))
                elif result.get("success"):
                    results["successful"] += 1
                else:
                    results["failed"] += 1
                    results["errors"].append(result.get("error", "Unknown error"))
        
        return results
    
    async def close(self):
        """Close the Graphiti connection."""
        try:
            await self.graphiti.close()
        except:
            pass

# Example usage function
async def demo_canton_graphiti():
    """Demonstrate Canton Graphiti integration."""
    
    print("🧪 Canton Graphiti Demo")
    print("=" * 30)
    
    # Initialize client
    client = CantonGraphitiClient(
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY"),
        use_openrouter=bool(os.getenv("OPENROUTER_API_KEY"))
    )
    
    try:
        # Initialize database
        await client.initialize()
        
        # Add some Canton episodes
        episodes = [
            {
                "content": "Canton is a privacy-preserving smart contract platform that enables financial institutions to transact directly with each other while maintaining data privacy and regulatory compliance.",
                "source_id": "canton_overview_001",
                "metadata": {"title": "Canton Overview", "type": "overview"}
            },
            {
                "content": "Participants in Canton are entities that can submit transactions to the network. Each participant maintains its own view of the ledger and only sees transactions they are authorized to view.",
                "source_id": "canton_participants_002", 
                "metadata": {"title": "Canton Participants", "type": "architecture"}
            }
        ]
        
        print("\n📝 Adding episodes...")
        for episode in episodes:
            result = await client.add_canton_episode(**episode)
            print(f"Episode {episode['source_id']}: {'✅' if result['success'] else '❌'}")
        
        # Search for context
        print("\n🔍 Searching for Canton context...")
        results = await client.search_canton_context("Canton participants privacy")
        print(f"Found {len(results)} results")
        
        for i, result in enumerate(results[:2]):
            print(f"\nResult {i+1}:")
            print(f"Content: {result['content'][:150]}...")
            print(f"Score: {result['score']:.3f}")
        
        # Get entity relationships
        print("\n🌐 Getting entity relationships...")
        entity_context = await client.get_entity_relationships("Participant")
        print(f"Context summary: {entity_context['context_summary'][:200]}...")
        
        # Build context for DSPy
        print("\n🧠 Building DSPy context...")
        test_content = "How do Canton participants maintain privacy?"
        dspy_context = await client.build_canton_context_for_dspy(test_content)
        print(f"DSPy context length: {len(dspy_context)} characters")
        
    finally:
        await client.close()
        print("\n✅ Demo complete!")

if __name__ == "__main__":
    asyncio.run(demo_canton_graphiti())