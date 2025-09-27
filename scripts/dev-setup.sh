#!/bin/bash
# Development environment setup script

echo "🐳 Setting up Canton GPT Development Environment"
echo "================================================"

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your API keys!"
    echo "   Required: OPENROUTER_API_KEY, FIRECRAWL_API_KEY"
fi

# Build and start development environment
echo "🔨 Building development containers..."
docker compose -f docker-compose.dev.yml build

echo "🚀 Starting development environment..."
docker compose -f docker-compose.dev.yml up -d

# Wait for services
echo "⏳ Waiting for services to start..."
sleep 10

# Test Neo4j connection
echo "🔍 Testing Neo4j connection..."
if docker compose -f docker-compose.dev.yml exec -T canton-dev python3 -c "
from neo4j import GraphDatabase
try:
    driver = GraphDatabase.driver('bolt://neo4j:7687', auth=('neo4j', 'canton-password'))
    with driver.session() as session:
        result = session.run('RETURN 1')
        print('✅ Neo4j connection successful!')
    driver.close()
except Exception as e:
    print(f'❌ Neo4j connection failed: {e}')
"; then
    echo "✅ Development environment ready!"
else
    echo "⚠️  Neo4j connection test failed, but containers are running"
fi

echo ""
echo "🎯 Development Environment Ready!"
echo "================================"
echo "📊 Neo4j Browser: http://localhost:7474"
echo "🔧 Enter dev container: docker compose -f docker-compose.dev.yml exec canton-dev bash"
echo "🧪 Run tests: docker compose -f docker-compose.dev.yml exec canton-dev python scripts/test_graphiti_simple.py"
echo "🛑 Stop: docker compose -f docker-compose.dev.yml down"
echo ""
echo "💡 Inside the container, you have:"
echo "   - Python 3.11 with all dependencies"
echo "   - Neo4j client"
echo "   - Graphiti-core"
echo "   - All project code at /app"