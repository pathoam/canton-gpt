#!/bin/bash
# Docker startup script for Canton GPT

echo "🐳 Starting Canton GPT with Docker"
echo "=================================="

# Check if Docker is available
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first:"
    echo "   https://docs.docker.com/get-docker/"
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose not found. Please install Docker Compose."
    exit 1
fi

# Determine docker compose command (newer versions use 'docker compose')
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

echo "✅ Using: $DOCKER_COMPOSE"

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your API keys before continuing!"
    echo "   Required: OPENROUTER_API_KEY, FIRECRAWL_API_KEY"
    exit 1
fi

# Create data directories
echo "📁 Creating data directories..."
mkdir -p data/{raw/{pdfs,web_content,images},processed,neo4j_import,chromadb}
mkdir -p logs

# Check what services to start
echo ""
echo "Select services to start:"
echo "1. Just Neo4j (minimal)"
echo "2. Neo4j + ChromaDB (full vector support)"
echo "3. All services including API (development)"

read -p "Enter choice (1-3): " choice

case $choice in
    1)
        echo "🚀 Starting Neo4j only..."
        $DOCKER_COMPOSE up -d neo4j
        ;;
    2)
        echo "🚀 Starting Neo4j + ChromaDB..."
        $DOCKER_COMPOSE --profile vector-db up -d
        ;;
    3)
        echo "🚀 Starting all services..."
        $DOCKER_COMPOSE --profile vector-db --profile api up -d
        ;;
    *)
        echo "❌ Invalid choice"
        exit 1
        ;;
esac

# Wait for services to be ready
echo ""
echo "⏳ Waiting for services to be ready..."
sleep 10

# Check Neo4j
echo "🔍 Checking Neo4j..."
if $DOCKER_COMPOSE exec neo4j cypher-shell -u neo4j -p canton-password "RETURN 1" &> /dev/null; then
    echo "✅ Neo4j is ready!"
    echo "🌐 Neo4j Browser: http://localhost:7474"
    echo "🔑 Username: neo4j | Password: canton-password"
else
    echo "⚠️  Neo4j still starting up... may take a few more seconds"
fi

# Check ChromaDB if running
if [ "$choice" -ge 2 ]; then
    echo "🔍 Checking ChromaDB..."
    if curl -s http://localhost:8000/api/v1/heartbeat &> /dev/null; then
        echo "✅ ChromaDB is ready!"
        echo "🌐 ChromaDB API: http://localhost:8000"
    else
        echo "⚠️  ChromaDB still starting up..."
    fi
fi

# Check API if running
if [ "$choice" -eq 3 ]; then
    echo "🔍 Checking Canton API..."
    if curl -s http://localhost:8080/api/status &> /dev/null; then
        echo "✅ Canton API is ready!"
        echo "🌐 Dashboard: http://localhost:8080"
    else
        echo "⚠️  Canton API still starting up..."
    fi
fi

echo ""
echo "✅ Startup complete!"
echo ""
echo "💡 Useful commands:"
echo "   View logs: $DOCKER_COMPOSE logs -f"
echo "   Stop services: $DOCKER_COMPOSE down"
echo "   View running containers: docker ps"
echo ""
echo "🔧 Next steps:"
echo "1. Open Neo4j Browser: http://localhost:7474"
echo "2. Test Graphiti: python scripts/test_graphiti.py"
echo "3. Run data ingestion with graph building"