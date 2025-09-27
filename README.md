# Canton GPT - RAG System for Canton Network

A comprehensive RAG (Retrieval-Augmented Generation) system and fine-tuning pipeline for Canton Network documentation and code generation.

## Overview

Canton GPT is a specialized AI system designed to:
- Collect and process Canton Network documentation, whitepapers, and code examples
- Build a temporal knowledge graph using Graphiti + Neo4j
- Generate synthetic training data using DSPy
- Fine-tune modern LLMs (Qwen models) for Canton-specific tasks
- Provide a Canton code generation RPC endpoint

## Features

- **Data Ingestion Pipeline**: Automated collection from Canton websites, PDFs, and documentation
- **Knowledge Graph**: Temporal graph database using Graphiti-core and Neo4j
- **Synthetic Data Generation**: Context-aware training data generation with DSPy
- **Web Dashboard**: Real-time monitoring and configuration interface
- **Model Management**: OpenRouter integration with model palette for easy switching
- **Docker Development Environment**: Complete containerized setup

## Quick Start

### Prerequisites

- Docker and Docker Compose
- API Keys:
  - OpenRouter API key (for model inference)
  - OpenAI API key (required for Graphiti)
  - Firecrawl API key (for web scraping)

### Setup

1. Clone the repository:
```bash
git clone https://github.com/yourusername/canton-gpt.git
cd canton-gpt
```

2. Copy the environment template and add your API keys:
```bash
cp .env.example .env
# Edit .env with your API keys
```

3. Start the development environment:
```bash
./run.sh dev
```

4. Access the dashboard:
- Dashboard: http://localhost:8080
- Neo4j Browser: http://localhost:7474 (neo4j/canton-password)

### Running the Pipeline

1. Initialize Graphiti (first time only):
```bash
curl -X POST http://localhost:8080/api/graphiti/initialize
```

2. Start data ingestion:
```bash
curl -X POST http://localhost:8080/api/start-pipeline
```

3. Monitor progress in the dashboard at http://localhost:8080

## Architecture

```
┌─────────────────┐     ┌──────────────┐     ┌─────────────┐
│   Firecrawl     │────▶│   Ingestion  │────▶│   Graphiti  │
│  Web Scraper    │     │   Pipeline   │     │  Knowledge  │
└─────────────────┘     └──────────────┘     │    Graph    │
                                              └─────────────┘
                                                     │
                                                     ▼
┌─────────────────┐     ┌──────────────┐     ┌─────────────┐
│   OpenRouter    │◀────│     DSPy     │◀────│    Neo4j    │
│   Model API     │     │   Synthetic  │     │   Database  │
└─────────────────┘     │     Data     │     └─────────────┘
                        └──────────────┘
```

## Project Structure

```
canton-gpt/
├── ingestion/           # Data collection and processing
│   ├── scrapers/       # Web scraping modules
│   ├── processors/     # Data processors and DSPy
│   └── pipelines/      # Main ingestion pipeline
├── rag_system/         # RAG and knowledge graph
│   └── graph_rag/      # Graphiti integration
├── monitoring/         # Web dashboard
│   ├── dashboard.py    # FastAPI backend
│   ├── templates/      # HTML templates
│   └── static/         # CSS and JS
├── data/              # Data storage
│   ├── raw/           # Raw scraped data
│   └── processed/     # Processed datasets
└── docker-compose.dev.yml  # Docker setup
```

## Development

### Adding New Data Sources

Edit `ingestion/config/sources.yaml`:
```yaml
urls:
  - url: https://your-canton-source.com
    scrape_config:
      depth: 2
```

### Running Tests

```bash
docker exec canton-dev python test_graphiti_integration.py
```

### Building for Production

```bash
./run.sh prod
```

## API Endpoints

- `GET /` - Dashboard UI
- `POST /api/start-pipeline` - Start ingestion
- `GET /api/status` - Pipeline status
- `POST /api/graphiti/initialize` - Initialize Graphiti
- `GET /api/graphiti/search?query=...` - Search knowledge graph
- `GET /api/openrouter/models` - List available models

## Configuration

### Model Selection
Access the model configuration page at http://localhost:8080/models to:
- Browse available OpenRouter models
- Add models to your palette
- Configure task-specific models
- Set cost limits and parameters

### Sources Configuration
Modify `ingestion/config/sources.yaml` to add Canton documentation sources.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT

## Acknowledgments

- Canton Network team for documentation
- Graphiti by Zep for temporal knowledge graphs
- DSPy for synthetic data generation
- OpenRouter for model access