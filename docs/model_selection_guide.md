# Model Selection Guide for Canton GPT

## Overview
Our system uses intelligent model selection to balance quality, speed, and cost when generating synthetic training data.

## Model Tiers

### 🚀 Fast Tier (Best for bulk processing)
Used for: Simple extraction, pattern matching, basic classification

| Model | Cost (per 1M tokens) | Speed | Use Cases |
|-------|---------------------|-------|-----------|
| **Claude 3 Haiku** | $0.25 input / $1.25 output | ~2s/request | Document chunking, metadata extraction |
| **Mistral 7B** | $0.07 input / $0.07 output | <1s/request | Keyword extraction, simple Q&A |
| **Llama 3.1 8B** | $0.06 input / $0.06 output | <1s/request | Basic text processing |

**Total cost for 1000 documents**: ~$2-5

### ⚖️ Balanced Tier (Quality + efficiency)
Used for: Q&A generation, code understanding, reasoning tasks

| Model | Cost (per 1M tokens) | Speed | Use Cases |
|-------|---------------------|-------|-----------|
| **Claude 3 Sonnet** | $3 input / $15 output | ~5s/request | Complex Q&A, code explanation |
| **GPT-4 Turbo** | $10 input / $30 output | ~8s/request | Technical reasoning, multi-step logic |
| **Mixtral 8x7B** | $0.24 input / $0.24 output | ~3s/request | Cost-effective reasoning |

**Total cost for 1000 documents**: ~$15-30

### 💎 Quality Tier (Maximum capability)
Used for: Tutorial creation, complex synthesis, creative tasks

| Model | Cost (per 1M tokens) | Speed | Use Cases |
|-------|---------------------|-------|-----------|
| **Claude 3 Opus** | $15 input / $75 output | ~10s/request | Complex tutorials, creative writing |
| **GPT-4** | $30 input / $60 output | ~15s/request | Advanced reasoning, code generation |
| **Llama 3.1 70B** | $0.80 input / $0.80 output | ~5s/request | Open-source alternative |

**Total cost for 1000 documents**: ~$50-100

## Task-Specific Selection Logic

### Document Processing
```python
def select_model_for_document_processing(doc_length, complexity):
    if doc_length < 1000:
        return "claude-3-haiku"  # Fast for short docs
    elif complexity == "technical":
        return "claude-3-sonnet"  # Better for technical content
    else:
        return "mistral-7b"  # Cost-effective for general content
```

### Question Generation
```python
def select_model_for_questions(content_type, difficulty):
    if difficulty == "advanced":
        return "claude-3-sonnet"  # Complex reasoning needed
    elif content_type == "code":
        return "gpt-4-turbo"  # Best for code understanding
    else:
        return "claude-3-haiku"  # Good enough for basic Q&A
```

### Code Explanation
```python
def select_model_for_code(language, complexity):
    if language in ["scala", "daml", "canton"]:
        return "gpt-4-turbo"  # Better with specialized languages
    elif complexity > 50:  # Lines of code
        return "claude-3-sonnet"  # Good for complex code
    else:
        return "mixtral-8x7b"  # Cost-effective for simple code
```

## DSPy Strategy Selection

Different DSPy techniques are used based on task:

### ChainOfThought (Default)
- **When**: Most tasks requiring step-by-step reasoning
- **Model preference**: Balanced tier
- **Example**: Explaining Canton consensus mechanism

### ReAct (Reasoning + Acting)
- **When**: Tasks requiring planning and execution
- **Model preference**: Quality tier
- **Example**: Creating multi-step tutorials

### ProgramOfThought
- **When**: Code generation and modification
- **Model preference**: Balanced/Quality tier
- **Example**: Writing Canton smart contracts

### Few-Shot Learning
- **When**: Pattern-based tasks with examples
- **Model preference**: Fast tier (can use simpler models)
- **Example**: Extracting entities from text

## Cost Optimization Strategies

### 1. Cascading Model Approach
```python
# Try cheaper model first, escalate if needed
try:
    result = generate_with_model("claude-3-haiku")
    if not validate_quality(result):
        result = generate_with_model("claude-3-sonnet")
except ComplexityError:
    result = generate_with_model("claude-3-opus")
```

### 2. Batch Processing
```python
# Group similar tasks for same model
fast_tasks = filter(lambda t: t.complexity == "low", tasks)
balanced_tasks = filter(lambda t: t.complexity == "medium", tasks)

# Process in batches with appropriate models
process_batch(fast_tasks, model="claude-3-haiku")
process_batch(balanced_tasks, model="claude-3-sonnet")
```

### 3. Dynamic Model Selection
```python
def dynamic_select(task, budget_remaining, quality_threshold):
    if budget_remaining < 10:
        return "mistral-7b"  # Force cheap model when low budget
    elif task.priority == "high":
        return "claude-3-opus"  # Use best for critical tasks
    else:
        return optimal_model_for_budget(task, budget_remaining)
```

## Real-World Example: Processing Canton Documentation

For a typical Canton whitepaper (50 pages):

1. **Initial Processing** (Claude 3 Haiku)
   - Extract text and structure: $0.02
   - Identify sections and topics: $0.03

2. **Q&A Generation** (Claude 3 Sonnet)
   - Generate 50 Q&A pairs: $0.50
   - Validate and refine: $0.30

3. **Code Examples** (GPT-4 Turbo)
   - Explain 10 code blocks: $0.40
   - Generate variations: $0.30

4. **Tutorial Creation** (Claude 3 Opus)
   - Create step-by-step guide: $1.00
   - Add examples and context: $0.50

**Total cost per document**: ~$3.05
**Training examples generated**: ~100

## Configuration File

The selection logic is configured in `ingestion/config/models.yaml`:

```yaml
dspy_config:
  model_selection:
    document_processing: "fast"
    question_generation: "balanced"
    code_explanation: "balanced"
    concept_extraction: "fast"
    tutorial_generation: "quality"
  
  # Override for specific content types
  content_overrides:
    whitepaper:
      all_tasks: "balanced"  # Use better models for important docs
    code_repository:
      code_explanation: "quality"  # Need best for code understanding
    blog_post:
      all_tasks: "fast"  # Can use cheaper models for blogs
```

## Monitoring and Adjustment

The system tracks:
- **Cost per task type**: Which tasks are most expensive
- **Quality metrics**: Success rate per model
- **Speed metrics**: Processing time per model
- **Budget usage**: Real-time cost tracking

Dashboard shows:
- Current model being used
- Cost accumulation
- Processing speed
- Quality scores

## Best Practices

1. **Start with fast models**: Test your pipeline with cheap models first
2. **Measure quality**: Validate output quality before scaling up
3. **Set budgets**: Use `max_cost_per_run` to prevent surprises
4. **Monitor performance**: Track which models work best for your content
5. **Iterate on prompts**: Better prompts can allow cheaper models
6. **Cache results**: Avoid re-processing same content
7. **Use batching**: Process multiple items with same model together

## Cost Examples for Full Pipeline

### Small Dataset (100 documents)
- Fast tier only: $5-10
- Mixed tiers: $30-50
- Quality tier only: $100-200

### Medium Dataset (1,000 documents)
- Fast tier only: $50-100
- Mixed tiers: $300-500
- Quality tier only: $1,000-2,000

### Large Dataset (10,000 documents)
- Fast tier only: $500-1,000
- Mixed tiers: $3,000-5,000
- Quality tier only: $10,000-20,000

## Customization

To customize model selection:

1. Edit `ingestion/config/models.yaml`
2. Modify tier assignments for each task type
3. Add new models to the tier lists
4. Adjust cost thresholds
5. Set quality minimums

The system will automatically apply your preferences!