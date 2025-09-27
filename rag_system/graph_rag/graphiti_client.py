"""Graphiti client for building and querying Canton knowledge graphs."""

import os
from typing import Dict, List, Optional, Any
from pathlib import Path
import json
import asyncio
from graphiti import Graphiti
from neo4j import GraphDatabase
import logging

logger = logging.getLogger(__name__)

class CantonGraphitiClient:
    """Client for managing Canton knowledge graph using Graphiti + Neo4j."""
    
    def __init__(
        self,
        neo4j_uri: Optional[str] = None,
        neo4j_user: Optional[str] = None,
        neo4j_password: Optional[str] = None,
        openrouter_api_key: Optional[str] = None
    ):
        """Initialize Graphiti client with Neo4j backend."""
        
        # Neo4j configuration
        self.neo4j_uri = neo4j_uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.neo4j_user = neo4j_user or os.getenv("NEO4J_USER", "neo4j")
        self.neo4j_password = neo4j_password or os.getenv("NEO4J_PASSWORD", "password")
        
        # OpenRouter for LLM calls
        self.openrouter_api_key = openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
        
        # Initialize Neo4j driver
        self.driver = GraphDatabase.driver(
            self.neo4j_uri,
            auth=(self.neo4j_user, self.neo4j_password)
        )
        
        # Initialize Graphiti
        self.graphiti = None
        self._initialize_graphiti()
        
        # Canton-specific entity types and relationships
        self.canton_entity_types = [
            "Concept",           # Canton concepts (privacy, consensus, etc.)
            "Component",         # System components (participant, domain, etc.)
            "Function",          # Code functions and methods
            "Class",             # Code classes and templates
            "Protocol",          # Network protocols
            "Algorithm",         # Consensus algorithms, crypto algorithms
            "DataStructure",     # Data types and structures
            "Configuration",     # Config options and settings
            "Example",           # Code examples and tutorials
            "Tool"               # Development tools and utilities
        ]
        
        self.canton_relationships = [
            "IMPLEMENTS",        # Component implements protocol
            "USES",              # Component uses another component
            "DEPENDS_ON",        # Dependency relationships
            "PART_OF",           # Hierarchical relationships
            "INTERACTS_WITH",    # Runtime interactions
            "CONFIGURES",        # Configuration relationships
            "ENABLES",           # Feature enablement
            "REQUIRES",          # Requirements
            "DEFINES",           # Definition relationships
            "EXTENDS"            # Inheritance/extension
        ]
    
    def _initialize_graphiti(self):
        """Initialize Graphiti with proper configuration."""
        try:
            # Configure Graphiti to use our Neo4j instance
            config = {
                "neo4j_uri": self.neo4j_uri,
                "neo4j_user": self.neo4j_user,
                "neo4j_password": self.neo4j_password,
                "llm_config": {
                    "provider": "openrouter",
                    "api_key": self.openrouter_api_key,
                    "model": "qwen/qwen-2.5-72b-instruct"  # Use our preferred model
                }
            }
            
            self.graphiti = Graphiti(config)
            logger.info("Graphiti initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Graphiti: {e}")
            self.graphiti = None
    
    def test_connection(self) -> bool:
        """Test Neo4j connection."""
        try:
            with self.driver.session() as session:
                result = session.run("RETURN 1 as test")
                return result.single()["test"] == 1
        except Exception as e:
            logger.error(f"Neo4j connection failed: {e}")
            return False
    
    async def ingest_document(
        self, 
        content: str, 
        metadata: Dict[str, Any],
        source_id: str
    ) -> Dict[str, Any]:
        """Ingest a document into the knowledge graph."""
        
        if not self.graphiti:
            return {"success": False, "error": "Graphiti not initialized"}
        
        try:
            # Use Graphiti to process the document
            result = await self.graphiti.add_episode(
                name=f"document_{source_id}",
                content=content,
                metadata=metadata
            )
            
            # Extract entities and relationships
            entities = await self._extract_canton_entities(content, metadata)
            relationships = await self._extract_canton_relationships(content, entities)
            
            # Store in Neo4j with Canton-specific structure
            with self.driver.session() as session:
                # Create document node
                session.run("""
                    MERGE (d:Document {id: $source_id})
                    SET d.title = $title,
                        d.source = $source,
                        d.type = $doc_type,
                        d.processed_at = datetime()
                """, {
                    "source_id": source_id,
                    "title": metadata.get("title", ""),
                    "source": metadata.get("source", ""),
                    "doc_type": metadata.get("type", "unknown")
                })
                
                # Create entities
                for entity in entities:
                    self._create_entity(session, entity, source_id)
                
                # Create relationships
                for rel in relationships:
                    self._create_relationship(session, rel, source_id)
            
            return {
                "success": True,
                "entities_created": len(entities),
                "relationships_created": len(relationships),
                "graphiti_result": result
            }
            
        except Exception as e:
            logger.error(f"Error ingesting document {source_id}: {e}")
            return {"success": False, "error": str(e)}
    
    async def _extract_canton_entities(self, content: str, metadata: Dict) -> List[Dict]:
        """Extract Canton-specific entities from content."""
        
        # Use LLM to extract structured entities
        prompt = f"""
        Extract Canton/distributed ledger entities from this technical content.
        
        Content: {content[:2000]}...
        
        Return a JSON list of entities with this structure:
        {{
            "name": "entity name",
            "type": "one of: {', '.join(self.canton_entity_types)}",
            "description": "brief description",
            "properties": {{"key": "value"}},
            "mentioned_at": "relevant excerpt where mentioned"
        }}
        
        Focus on:
        - Canton concepts (privacy model, consensus, sub-transactions)
        - System components (participants, domains, sequencers, mediators)
        - Code elements (functions, classes, templates)
        - Protocols and algorithms
        - Configuration options
        """
        
        # This would use your OpenRouter client
        # For now, using simple keyword extraction as fallback
        entities = []
        
        # Canton-specific keyword patterns
        canton_patterns = {
            "Component": ["participant", "domain", "sequencer", "mediator", "canton", "daml"],
            "Concept": ["privacy", "consensus", "sub-transaction", "commitment", "synchronization"],
            "Protocol": ["topology", "protocol", "network", "communication"],
            "Function": ["def ", "function ", "method "],
            "Class": ["class ", "template ", "object "],
            "Configuration": ["config", "setting", "parameter", "option"]
        }
        
        content_lower = content.lower()
        
        for entity_type, keywords in canton_patterns.items():
            for keyword in keywords:
                if keyword in content_lower:
                    # Find context around the keyword
                    start = content_lower.find(keyword)
                    context_start = max(0, start - 100)
                    context_end = min(len(content), start + 200)
                    context = content[context_start:context_end]
                    
                    entities.append({
                        "name": keyword.title(),
                        "type": entity_type,
                        "description": f"Canton {entity_type.lower()}: {keyword}",
                        "properties": {
                            "source_type": metadata.get("type", "unknown"),
                            "confidence": 0.8
                        },
                        "mentioned_at": context.strip()
                    })
        
        return entities
    
    async def _extract_canton_relationships(self, content: str, entities: List[Dict]) -> List[Dict]:
        """Extract relationships between Canton entities."""
        
        relationships = []
        
        # Simple relationship extraction based on proximity and patterns
        for i, entity1 in enumerate(entities):
            for j, entity2 in enumerate(entities[i+1:], i+1):
                
                # Check if entities are mentioned near each other
                name1, name2 = entity1["name"].lower(), entity2["name"].lower()
                content_lower = content.lower()
                
                # Find both entities in content
                pos1 = content_lower.find(name1)
                pos2 = content_lower.find(name2)
                
                if pos1 != -1 and pos2 != -1 and abs(pos1 - pos2) < 500:
                    # Determine relationship type based on context
                    relationship_type = self._infer_relationship_type(
                        entity1, entity2, content[min(pos1, pos2):max(pos1, pos2) + 100]
                    )
                    
                    if relationship_type:
                        relationships.append({
                            "from_entity": entity1["name"],
                            "to_entity": entity2["name"],
                            "type": relationship_type,
                            "properties": {
                                "confidence": 0.7,
                                "context": content[min(pos1, pos2):max(pos1, pos2) + 100]
                            }
                        })
        
        return relationships
    
    def _infer_relationship_type(self, entity1: Dict, entity2: Dict, context: str) -> Optional[str]:
        """Infer relationship type from context."""
        
        context_lower = context.lower()
        
        # Pattern-based relationship inference
        if "uses" in context_lower or "utilizing" in context_lower:
            return "USES"
        elif "implements" in context_lower or "implementation" in context_lower:
            return "IMPLEMENTS"
        elif "depends" in context_lower or "requires" in context_lower:
            return "DEPENDS_ON"
        elif "part of" in context_lower or "component of" in context_lower:
            return "PART_OF"
        elif "interacts" in context_lower or "communicates" in context_lower:
            return "INTERACTS_WITH"
        elif "configures" in context_lower or "configuration" in context_lower:
            return "CONFIGURES"
        elif "enables" in context_lower or "allows" in context_lower:
            return "ENABLES"
        elif "defines" in context_lower or "definition" in context_lower:
            return "DEFINES"
        elif "extends" in context_lower or "inherits" in context_lower:
            return "EXTENDS"
        
        # Default relationship for co-occurring entities
        return "RELATES_TO"
    
    def _create_entity(self, session, entity: Dict, source_id: str):
        """Create entity node in Neo4j."""
        
        query = f"""
        MERGE (e:{entity['type']} {{name: $name}})
        SET e.description = $description,
            e.properties = $properties,
            e.mentioned_at = $mentioned_at,
            e.updated_at = datetime()
        
        WITH e
        MATCH (d:Document {{id: $source_id}})
        MERGE (e)-[:MENTIONED_IN]->(d)
        """
        
        session.run(query, {
            "name": entity["name"],
            "description": entity["description"],
            "properties": json.dumps(entity["properties"]),
            "mentioned_at": entity["mentioned_at"],
            "source_id": source_id
        })
    
    def _create_relationship(self, session, relationship: Dict, source_id: str):
        """Create relationship in Neo4j."""
        
        rel_type = relationship["type"]
        
        query = f"""
        MATCH (from_entity {{name: $from_name}})
        MATCH (to_entity {{name: $to_name}})
        MERGE (from_entity)-[r:{rel_type}]->(to_entity)
        SET r.properties = $properties,
            r.context = $context,
            r.source_id = $source_id,
            r.created_at = datetime()
        """
        
        session.run(query, {
            "from_name": relationship["from_entity"],
            "to_name": relationship["to_entity"],
            "properties": json.dumps(relationship["properties"]),
            "context": relationship["properties"].get("context", ""),
            "source_id": source_id
        })
    
    def get_entity_context(self, entity_name: str, depth: int = 2) -> Dict[str, Any]:
        """Get rich context for an entity including connected entities."""
        
        with self.driver.session() as session:
            # Get entity and its neighborhood
            query = """
            MATCH (e {name: $entity_name})
            OPTIONAL MATCH (e)-[r1]-(connected1)
            OPTIONAL MATCH (connected1)-[r2]-(connected2)
            WHERE id(connected2) <> id(e)
            
            RETURN e,
                   collect(DISTINCT {entity: connected1, relationship: r1}) as direct_connections,
                   collect(DISTINCT {entity: connected2, relationship: r2}) as indirect_connections
            LIMIT 1
            """
            
            result = session.run(query, {"entity_name": entity_name})
            record = result.single()
            
            if not record:
                return {"entity": None, "context": "Entity not found"}
            
            entity = dict(record["e"])
            direct = record["direct_connections"]
            indirect = record["indirect_connections"]
            
            return {
                "entity": entity,
                "direct_connections": direct,
                "indirect_connections": indirect,
                "context_summary": self._build_context_summary(entity, direct, indirect)
            }
    
    def _build_context_summary(self, entity: Dict, direct: List, indirect: List) -> str:
        """Build a natural language context summary."""
        
        context_parts = [f"{entity['name']} is a {entity.get('description', 'Canton entity')}."]
        
        if direct:
            connections = [f"{conn['relationship'].type} {conn['entity']['name']}" 
                          for conn in direct[:5]]  # Limit to avoid very long context
            context_parts.append(f"It directly {', '.join(connections)}.")
        
        if indirect:
            related = [conn['entity']['name'] for conn in indirect[:3]]
            context_parts.append(f"It's also related to {', '.join(related)}.")
        
        return " ".join(context_parts)
    
    def search_entities(self, query: str, entity_types: Optional[List[str]] = None) -> List[Dict]:
        """Search for entities matching a query."""
        
        with self.driver.session() as session:
            cypher_query = """
            MATCH (e)
            WHERE e.name CONTAINS $query OR e.description CONTAINS $query
            """
            
            if entity_types:
                type_filter = " OR ".join([f"e:{etype}" for etype in entity_types])
                cypher_query += f" AND ({type_filter})"
            
            cypher_query += """
            RETURN e, labels(e) as types
            ORDER BY e.name
            LIMIT 20
            """
            
            results = session.run(cypher_query, {"query": query})
            
            return [
                {
                    "entity": dict(record["e"]),
                    "types": record["types"]
                }
                for record in results
            ]
    
    def close(self):
        """Close the Neo4j driver connection."""
        if self.driver:
            self.driver.close()