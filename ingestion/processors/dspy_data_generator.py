"""DSPy-based synthetic data generation for Canton training data."""

import dspy
from typing import Dict, List, Optional, Any
import json
from pathlib import Path
import re
import os

# Configure DSPy to use OpenRouter
def get_openrouter_lm(model: str = "qwen/qwen-2.5-72b-instruct"):
    """Get a DSPy LM configured for OpenRouter."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OpenRouter API key required. Set OPENROUTER_API_KEY environment variable.")
    
    # Use DSPy's LM class with OpenRouter configuration
    return dspy.LM(
        model=f"openrouter/{model}",
        api_key=api_key,
        api_base="https://openrouter.ai/api/v1",
        temperature=0.7,
        max_tokens=2000
    )

class DocumentProcessor(dspy.Signature):
    """Process raw document content into structured training data."""
    document_content = dspy.InputField(desc="Raw document content to process")
    source_url = dspy.InputField(desc="Source URL or filename")
    
    processed_content = dspy.OutputField(desc="Cleaned and structured content")
    key_concepts = dspy.OutputField(desc="List of key technical concepts found")
    content_type = dspy.OutputField(desc="Type of content (tutorial, reference, example, etc.)")

class QuestionGenerator(dspy.Signature):
    """Generate diverse questions from Canton documentation content."""
    content = dspy.InputField(desc="Technical content about Canton/Daml")
    context = dspy.InputField(desc="Additional context from surrounding content")
    
    question = dspy.OutputField(desc="Natural question about the content")
    answer = dspy.OutputField(desc="Comprehensive answer based on the content")
    difficulty = dspy.OutputField(desc="Difficulty level: beginner, intermediate, advanced")

class CodeExplainer(dspy.Signature):
    """Generate explanations for code examples."""
    code = dspy.InputField(desc="Code snippet to explain")
    language = dspy.InputField(desc="Programming language")
    context = dspy.InputField(desc="Context about what this code is demonstrating")
    
    explanation = dspy.OutputField(desc="Clear explanation of what the code does")
    purpose = dspy.OutputField(desc="Why this code pattern is useful")
    related_concepts = dspy.OutputField(desc="Related Canton/blockchain concepts")

class ConceptExtractor(dspy.Signature):
    """Extract and define key Canton concepts from text."""
    text = dspy.InputField(desc="Text containing Canton/distributed ledger concepts")
    
    concept = dspy.OutputField(desc="Main concept being discussed")
    definition = dspy.OutputField(desc="Clear definition of the concept")
    example_usage = dspy.OutputField(desc="Example of how this concept is used")

class TutorialGenerator(dspy.Signature):
    """Generate step-by-step tutorials from documentation."""
    content = dspy.InputField(desc="Technical documentation content")
    topic = dspy.InputField(desc="Specific topic to create tutorial for")
    
    tutorial_steps = dspy.OutputField(desc="Step-by-step tutorial instructions")
    prerequisites = dspy.OutputField(desc="What users need to know beforehand")
    expected_outcome = dspy.OutputField(desc="What users will accomplish")

class DSPyDataGenerator:
    """Generate high-quality synthetic training data using DSPy."""
    
    def __init__(self, model_name: Optional[str] = None, use_openrouter: bool = True):
        """Initialize DSPy with specified model.
        
        Args:
            model_name: Model to use. If use_openrouter=True, should be OpenRouter model path
            use_openrouter: Whether to use OpenRouter API (default: True)
        """
        if use_openrouter:
            # Use OpenRouter with various model options
            default_models = {
                'fast': 'anthropic/claude-3-haiku-20240307',  # Fast & cheap
                'balanced': 'anthropic/claude-3-sonnet-20240229',  # Good balance
                'quality': 'anthropic/claude-3-opus-20240229',  # Best quality
                'gpt4': 'openai/gpt-4-turbo-preview',  # GPT-4 Turbo
                'mixtral': 'mistralai/mixtral-8x7b-instruct',  # Open source
                'llama': 'meta-llama/llama-3.1-70b-instruct',  # Llama 3.1
            }
            
            model = model_name or default_models['fast']
            
            # Initialize OpenRouter
            lm = get_openrouter_lm(model=model)
            dspy.settings.configure(lm=lm)
            
            print(f"✅ DSPy configured with OpenRouter using model: {model}")
            
        else:
            # Fallback to OpenAI directly
            model = model_name or "gpt-4o-mini"
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("Either OPENROUTER_API_KEY or OPENAI_API_KEY must be set")
            
            lm = dspy.LM(
                model=f"openai/{model}",
                api_key=api_key,
                temperature=0.7,
                max_tokens=2000
            )
            dspy.settings.configure(lm=lm)
            
            print(f"✅ DSPy configured with OpenAI using model: {model}")
        
        # Initialize DSPy modules with different strategies
        self.processor = dspy.ChainOfThought(DocumentProcessor)
        self.question_gen = dspy.ChainOfThought(QuestionGenerator)
        self.code_explainer = dspy.ChainOfThought(CodeExplainer)
        self.concept_extractor = dspy.ChainOfThought(ConceptExtractor)
        self.tutorial_gen = dspy.ChainOfThought(TutorialGenerator)
        
        # You can also use different techniques:
        # self.question_gen = dspy.ReAct(QuestionGenerator)  # For reasoning
        # self.code_explainer = dspy.ProgramOfThought(CodeExplainer)  # For code
        
        self.output_dir = Path("./data/processed/synthetic")
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def process_document(self, content: str, source: str) -> Dict[str, Any]:
        """Process a document and extract structured information."""
        try:
            result = self.processor(
                document_content=content,
                source_url=source
            )
            
            return {
                'source': source,
                'processed_content': result.processed_content,
                'key_concepts': result.key_concepts,
                'content_type': result.content_type,
                'success': True
            }
        except Exception as e:
            return {
                'source': source,
                'error': str(e),
                'success': False
            }
    
    def generate_qa_pairs(self, content: str, context: str = "", num_pairs: int = 3) -> List[Dict]:
        """Generate diverse Q&A pairs from content."""
        qa_pairs = []
        
        # Split content into chunks for diverse question generation
        chunks = self._chunk_content(content, chunk_size=500)
        
        for i, chunk in enumerate(chunks[:num_pairs]):
            try:
                result = self.question_gen(
                    content=chunk,
                    context=context
                )
                
                qa_pairs.append({
                    'type': 'qa_pair',
                    'question': result.question,
                    'answer': result.answer,
                    'difficulty': result.difficulty,
                    'chunk_index': i,
                    'source_content': chunk[:200] + "..." if len(chunk) > 200 else chunk
                })
            except Exception as e:
                print(f"Error generating Q&A pair {i}: {str(e)}")
                continue
        
        return qa_pairs
    
    def explain_code(self, code: str, language: str, context: str = "") -> Dict:
        """Generate explanation for code snippet."""
        try:
            result = self.code_explainer(
                code=code,
                language=language,
                context=context
            )
            
            return {
                'type': 'code_explanation',
                'code': code,
                'language': language,
                'explanation': result.explanation,
                'purpose': result.purpose,
                'related_concepts': result.related_concepts,
                'success': True
            }
        except Exception as e:
            return {
                'type': 'code_explanation',
                'code': code,
                'language': language,
                'error': str(e),
                'success': False
            }
    
    def extract_concepts(self, text: str) -> List[Dict]:
        """Extract and define key concepts from text."""
        concepts = []
        
        # Split text into paragraphs for concept extraction
        paragraphs = [p.strip() for p in text.split('\n\n') if len(p.strip()) > 50]
        
        for paragraph in paragraphs[:5]:  # Limit to avoid rate limits
            try:
                result = self.concept_extractor(text=paragraph)
                
                concepts.append({
                    'type': 'concept_definition',
                    'concept': result.concept,
                    'definition': result.definition,
                    'example_usage': result.example_usage,
                    'source_paragraph': paragraph[:150] + "..." if len(paragraph) > 150 else paragraph
                })
            except Exception as e:
                print(f"Error extracting concept: {str(e)}")
                continue
        
        return concepts
    
    def generate_tutorial(self, content: str, topic: str) -> Dict:
        """Generate a tutorial from documentation content."""
        try:
            result = self.tutorial_gen(
                content=content,
                topic=topic
            )
            
            return {
                'type': 'tutorial',
                'topic': topic,
                'steps': result.tutorial_steps,
                'prerequisites': result.prerequisites,
                'expected_outcome': result.expected_outcome,
                'success': True
            }
        except Exception as e:
            return {
                'type': 'tutorial',
                'topic': topic,
                'error': str(e),
                'success': False
            }
    
    def process_scraped_data(self, scraped_data: Dict) -> Dict:
        """Process scraped web/PDF data into training examples."""
        all_examples = []
        
        # Process the main content
        processed_doc = self.process_document(
            content=scraped_data.get('content', ''),
            source=scraped_data.get('source', '')
        )
        
        if processed_doc.get('success'):
            content = processed_doc['processed_content']
            
            # Generate Q&A pairs
            qa_pairs = self.generate_qa_pairs(content)
            all_examples.extend(qa_pairs)
            
            # Extract concepts
            concepts = self.extract_concepts(content)
            all_examples.extend(concepts)
            
            # Process code blocks
            for code_block in scraped_data.get('code_blocks', []):
                code_explanation = self.explain_code(
                    code=code_block.get('code', ''),
                    language=code_block.get('language', 'text'),
                    context=content[:300]  # Provide context
                )
                if code_explanation.get('success'):
                    all_examples.append(code_explanation)
            
            # Generate tutorials for complex topics
            if len(content) > 1000 and 'tutorial' in scraped_data.get('content_type', '').lower():
                tutorial = self.generate_tutorial(
                    content=content,
                    topic=processed_doc.get('key_concepts', 'Canton Development')
                )
                if tutorial.get('success'):
                    all_examples.append(tutorial)
        
        return {
            'source': scraped_data.get('source', ''),
            'processed_document': processed_doc,
            'training_examples': all_examples,
            'total_examples': len(all_examples)
        }
    
    def _chunk_content(self, content: str, chunk_size: int = 500) -> List[str]:
        """Split content into manageable chunks."""
        # Split by paragraphs first
        paragraphs = content.split('\n\n')
        chunks = []
        current_chunk = ""
        
        for paragraph in paragraphs:
            if len(current_chunk) + len(paragraph) < chunk_size:
                current_chunk += paragraph + "\n\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = paragraph + "\n\n"
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def create_training_dataset(self, processed_examples: List[Dict]) -> Dict:
        """Create a structured training dataset from processed examples."""
        dataset = {
            'metadata': {
                'total_examples': 0,
                'example_types': {},
                'sources': set()
            },
            'examples': []
        }
        
        for example_batch in processed_examples:
            dataset['metadata']['sources'].add(example_batch.get('source', 'unknown'))
            
            for example in example_batch.get('training_examples', []):
                example_type = example.get('type', 'unknown')
                
                # Convert to standard training format
                if example_type == 'qa_pair':
                    training_example = {
                        'instruction': example['question'],
                        'response': example['answer'],
                        'metadata': {
                            'type': 'qa_pair',
                            'difficulty': example.get('difficulty', 'intermediate'),
                            'source': example_batch.get('source', '')
                        }
                    }
                
                elif example_type == 'code_explanation':
                    training_example = {
                        'instruction': f"Explain this {example['language']} code:\n\n```{example['language']}\n{example['code']}\n```",
                        'response': f"{example['explanation']}\n\nPurpose: {example['purpose']}\n\nRelated concepts: {example['related_concepts']}",
                        'metadata': {
                            'type': 'code_explanation',
                            'language': example['language'],
                            'source': example_batch.get('source', '')
                        }
                    }
                
                elif example_type == 'concept_definition':
                    training_example = {
                        'instruction': f"What is {example['concept']} in the context of Canton/distributed ledgers?",
                        'response': f"{example['definition']}\n\nExample usage: {example['example_usage']}",
                        'metadata': {
                            'type': 'concept_definition',
                            'concept': example['concept'],
                            'source': example_batch.get('source', '')
                        }
                    }
                
                elif example_type == 'tutorial':
                    training_example = {
                        'instruction': f"Create a tutorial for {example['topic']}",
                        'response': f"Prerequisites: {example['prerequisites']}\n\nSteps:\n{example['steps']}\n\nExpected outcome: {example['expected_outcome']}",
                        'metadata': {
                            'type': 'tutorial',
                            'topic': example['topic'],
                            'source': example_batch.get('source', '')
                        }
                    }
                
                else:
                    continue  # Skip unknown types
                
                dataset['examples'].append(training_example)
                dataset['metadata']['example_types'][example_type] = dataset['metadata']['example_types'].get(example_type, 0) + 1
        
        dataset['metadata']['total_examples'] = len(dataset['examples'])
        dataset['metadata']['sources'] = list(dataset['metadata']['sources'])
        
        return dataset
    
    def save_dataset(self, dataset: Dict, filename: str = "canton_training_dataset.json"):
        """Save the training dataset to file."""
        output_path = self.output_dir / filename
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(dataset, f, indent=2, ensure_ascii=False)
        
        print(f"Dataset saved to {output_path}")
        print(f"Total examples: {dataset['metadata']['total_examples']}")
        print(f"Example types: {dataset['metadata']['example_types']}")
        print(f"Sources: {len(dataset['metadata']['sources'])}")
        
        return output_path