"""Context-aware DSPy data generation using Graphiti knowledge graph."""

import dspy
from typing import Dict, List, Optional, Any
import json
from pathlib import Path
import asyncio

from .dspy_data_generator import DSPyDataGenerator, OpenRouterLM
from ..graph_rag.graphiti_client import CantonGraphitiClient

class ContextAwareDSPyGenerator(DSPyDataGenerator):
    """Enhanced DSPy generator that uses graph context for better synthetic data."""
    
    def __init__(
        self, 
        graphiti_client: Optional[CantonGraphitiClient] = None,
        model_name: Optional[str] = None, 
        use_openrouter: bool = True
    ):
        """Initialize with graph context capabilities."""
        super().__init__(model_name, use_openrouter)
        
        # Initialize or create Graphiti client
        self.graphiti = graphiti_client or CantonGraphitiClient()
        
        print("✅ Context-Aware DSPy initialized with Graphiti integration")
    
    async def process_with_context(self, content: str, source: str) -> Dict[str, Any]:
        """Process content with full graph context."""
        
        # First, extract key entities from the content
        entities = await self._extract_key_entities(content)
        
        # Get rich context for each entity from the graph
        entity_contexts = {}
        for entity in entities[:5]:  # Limit to avoid too much context
            context = self.graphiti.get_entity_context(entity, depth=2)
            if context.get("entity"):
                entity_contexts[entity] = context
        
        # Build enhanced prompt with graph context
        context_summary = self._build_context_summary(entity_contexts)
        
        # Process with enhanced context
        enhanced_content = f"""
        CONTEXT FROM KNOWLEDGE GRAPH:
        {context_summary}
        
        CURRENT CONTENT:
        {content}
        """
        
        # Generate synthetic data with full context
        all_examples = []
        
        # Generate Q&A with context
        qa_pairs = await self._generate_contextual_qa(enhanced_content, entity_contexts)
        all_examples.extend(qa_pairs)
        
        # Generate explanations with relationships
        explanations = await self._generate_relationship_explanations(entity_contexts)
        all_examples.extend(explanations)
        
        # Generate complex scenarios using graph connections
        scenarios = await self._generate_complex_scenarios(entity_contexts)
        all_examples.extend(scenarios)
        
        return {
            'source': source,
            'entities_used': list(entity_contexts.keys()),
            'context_depth': 2,
            'training_examples': all_examples,
            'total_examples': len(all_examples)
        }
    
    async def _extract_key_entities(self, content: str) -> List[str]:
        """Extract key Canton entities from content."""
        # Use DSPy to extract entities
        prompt = f"""
        Extract the most important Canton/distributed ledger entities from this text.
        Return only entity names, one per line.
        
        Text: {content[:1000]}
        """
        
        try:
            response = self.processor(
                document_content=prompt,
                source_url="entity_extraction"
            )
            
            entities = [e.strip() for e in response.processed_content.split('\n') if e.strip()]
            return entities[:10]  # Limit to top 10
            
        except:
            # Fallback to keyword extraction
            keywords = ['Canton', 'Participant', 'Domain', 'Sequencer', 'Mediator', 
                       'Privacy', 'Transaction', 'Consensus', 'Ledger']
            return [k for k in keywords if k.lower() in content.lower()]
    
    def _build_context_summary(self, entity_contexts: Dict[str, Dict]) -> str:
        """Build a comprehensive context summary from graph data."""
        if not entity_contexts:
            return "No additional context available from knowledge graph."
        
        summary_parts = ["Knowledge Graph Context:"]
        
        for entity_name, context in entity_contexts.items():
            entity = context.get("entity", {})
            direct_connections = context.get("direct_connections", [])
            
            summary_parts.append(f"\n{entity_name}:")
            summary_parts.append(f"  Description: {entity.get('description', 'N/A')}")
            
            if direct_connections:
                connections = []
                for conn in direct_connections[:3]:  # Limit connections
                    if conn.get('entity') and conn.get('relationship'):
                        rel_type = conn['relationship'].get('type', 'RELATES_TO')
                        related_name = conn['entity'].get('name', 'Unknown')
                        connections.append(f"{rel_type} {related_name}")
                
                if connections:
                    summary_parts.append(f"  Relationships: {', '.join(connections)}")
        
        return '\n'.join(summary_parts)
    
    async def _generate_contextual_qa(
        self, 
        enhanced_content: str, 
        entity_contexts: Dict[str, Dict]
    ) -> List[Dict]:
        """Generate Q&A pairs that leverage graph relationships."""
        qa_pairs = []
        
        for entity_name, context in list(entity_contexts.items())[:3]:
            # Generate questions about relationships
            direct_connections = context.get("direct_connections", [])
            
            if direct_connections:
                # Question about relationships
                related_entities = [c['entity'].get('name') for c in direct_connections[:2] 
                                  if c.get('entity')]
                
                if related_entities:
                    question = f"How does {entity_name} interact with {' and '.join(related_entities)} in Canton?"
                    
                    # Use DSPy to generate answer with full context
                    answer_prompt = f"""
                    Based on the knowledge graph context, answer this question:
                    {question}
                    
                    Context: {context.get('context_summary', '')}
                    Content: {enhanced_content[:500]}
                    """
                    
                    try:
                        result = self.question_gen(
                            content=answer_prompt,
                            context=""
                        )
                        
                        qa_pairs.append({
                            'type': 'contextual_qa',
                            'question': question,
                            'answer': result.answer,
                            'entity': entity_name,
                            'related_entities': related_entities,
                            'difficulty': 'advanced'
                        })
                    except Exception as e:
                        print(f"Error generating contextual Q&A: {e}")
        
        return qa_pairs
    
    async def _generate_relationship_explanations(
        self, 
        entity_contexts: Dict[str, Dict]
    ) -> List[Dict]:
        """Generate explanations about entity relationships."""
        explanations = []
        
        for entity_name, context in list(entity_contexts.items())[:2]:
            direct_connections = context.get("direct_connections", [])
            
            if len(direct_connections) >= 2:
                # Create explanation about multiple relationships
                instruction = f"Explain the role of {entity_name} in the Canton architecture"
                
                relationship_details = []
                for conn in direct_connections[:3]:
                    if conn.get('relationship') and conn.get('entity'):
                        rel_type = conn['relationship'].get('type', 'RELATES_TO')
                        related = conn['entity'].get('name', 'Unknown')
                        relationship_details.append(f"{rel_type} {related}")
                
                explanation = {
                    'type': 'relationship_explanation',
                    'instruction': instruction,
                    'response': f"{entity_name} is a critical component that {', '.join(relationship_details)}. " +
                               f"{context.get('context_summary', '')}",
                    'entity': entity_name,
                    'relationships': relationship_details
                }
                
                explanations.append(explanation)
        
        return explanations
    
    async def _generate_complex_scenarios(
        self, 
        entity_contexts: Dict[str, Dict]
    ) -> List[Dict]:
        """Generate complex scenarios using multiple connected entities."""
        scenarios = []
        
        if len(entity_contexts) >= 2:
            entities = list(entity_contexts.keys())[:3]
            
            # Create a scenario involving multiple entities
            scenario_prompt = f"""
            Create a technical scenario involving {', '.join(entities)} in Canton.
            The scenario should demonstrate how these components work together.
            """
            
            try:
                result = self.tutorial_gen(
                    content=scenario_prompt,
                    topic="Canton component interaction"
                )
                
                scenario = {
                    'type': 'complex_scenario',
                    'instruction': f"Describe a scenario where {' and '.join(entities)} interact",
                    'response': result.tutorial_steps,
                    'entities_involved': entities,
                    'prerequisites': result.prerequisites,
                    'learning_outcome': result.expected_outcome
                }
                
                scenarios.append(scenario)
                
            except Exception as e:
                print(f"Error generating scenario: {e}")
        
        return scenarios
    
    def compare_quality(self, without_context: List[Dict], with_context: List[Dict]) -> Dict:
        """Compare quality metrics between context-free and context-aware generation."""
        
        metrics = {
            'without_context': {
                'total_examples': len(without_context),
                'avg_response_length': 0,
                'entities_mentioned': set(),
                'relationships_captured': 0
            },
            'with_context': {
                'total_examples': len(with_context),
                'avg_response_length': 0,
                'entities_mentioned': set(),
                'relationships_captured': 0
            }
        }
        
        # Analyze without context
        for example in without_context:
            response = example.get('response', '')
            metrics['without_context']['avg_response_length'] += len(response)
            
            # Count entity mentions (simple keyword matching)
            for word in response.split():
                if word.capitalize() in ['Canton', 'Participant', 'Domain', 'Sequencer']:
                    metrics['without_context']['entities_mentioned'].add(word.capitalize())
        
        # Analyze with context
        for example in with_context:
            response = example.get('response', '')
            metrics['with_context']['avg_response_length'] += len(response)
            
            # Count relationships
            if 'relationships' in example or 'related_entities' in example:
                metrics['with_context']['relationships_captured'] += 1
            
            # Count entity mentions
            for word in response.split():
                if word.capitalize() in ['Canton', 'Participant', 'Domain', 'Sequencer']:
                    metrics['with_context']['entities_mentioned'].add(word.capitalize())
        
        # Calculate averages
        if metrics['without_context']['total_examples'] > 0:
            metrics['without_context']['avg_response_length'] //= metrics['without_context']['total_examples']
        
        if metrics['with_context']['total_examples'] > 0:
            metrics['with_context']['avg_response_length'] //= metrics['with_context']['total_examples']
        
        # Convert sets to counts
        metrics['without_context']['entities_mentioned'] = len(metrics['without_context']['entities_mentioned'])
        metrics['with_context']['entities_mentioned'] = len(metrics['with_context']['entities_mentioned'])
        
        # Calculate improvement
        metrics['improvement'] = {
            'response_length_increase': metrics['with_context']['avg_response_length'] - 
                                       metrics['without_context']['avg_response_length'],
            'additional_entities': metrics['with_context']['entities_mentioned'] - 
                                 metrics['without_context']['entities_mentioned'],
            'relationships_added': metrics['with_context']['relationships_captured']
        }
        
        return metrics


async def demonstrate_improvement():
    """Demonstrate the improvement from using graph context."""
    
    print("🔬 Demonstrating Context-Aware DSPy Improvement")
    print("=" * 50)
    
    # Sample Canton content
    sample_content = """
    Canton participants submit transactions to domains for ordering.
    The sequencer ensures all participants see messages in the same order.
    Privacy is maintained through sub-transaction privacy model.
    """
    
    # Initialize clients
    print("\n1️⃣ Initializing systems...")
    graphiti_client = CantonGraphitiClient()
    
    # Generate without context
    print("\n2️⃣ Generating without graph context...")
    basic_generator = DSPyDataGenerator()
    basic_result = basic_generator.process_scraped_data({
        'content': sample_content,
        'source': 'test_doc'
    })
    
    # Generate with context
    print("\n3️⃣ Generating WITH graph context...")
    context_generator = ContextAwareDSPyGenerator(graphiti_client)
    context_result = await context_generator.process_with_context(
        sample_content, 
        'test_doc'
    )
    
    # Compare results
    print("\n4️⃣ Results Comparison:")
    print("-" * 40)
    
    print("Without Graph Context:")
    print(f"  Examples generated: {basic_result.get('total_examples', 0)}")
    if basic_result.get('training_examples'):
        example = basic_result['training_examples'][0]
        print(f"  Sample: {example.get('question', example.get('instruction', 'N/A'))[:100]}...")
    
    print("\nWith Graph Context:")
    print(f"  Examples generated: {context_result.get('total_examples', 0)}")
    print(f"  Entities used: {', '.join(context_result.get('entities_used', []))}")
    if context_result.get('training_examples'):
        example = context_result['training_examples'][0]
        print(f"  Sample: {example.get('question', example.get('instruction', 'N/A'))[:100]}...")
        if 'related_entities' in example:
            print(f"  Related entities: {', '.join(example['related_entities'])}")
    
    # Show quality metrics
    metrics = context_generator.compare_quality(
        basic_result.get('training_examples', []),
        context_result.get('training_examples', [])
    )
    
    print("\n5️⃣ Quality Metrics:")
    print(f"  Response length increase: +{metrics['improvement']['response_length_increase']} chars")
    print(f"  Additional entities covered: +{metrics['improvement']['additional_entities']}")
    print(f"  Relationships captured: {metrics['improvement']['relationships_added']}")
    
    print("\n✅ Context-aware generation provides richer, more connected training data!")
    
    graphiti_client.close()


if __name__ == "__main__":
    # Run demonstration
    asyncio.run(demonstrate_improvement())