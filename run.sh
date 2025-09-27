#!/bin/bash
# Canton GPT Docker Management Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_color() {
    echo -e "${2}${1}${NC}"
}

# Function to show usage
show_usage() {
    echo "Canton GPT Docker Management"
    echo "============================"
    echo ""
    echo "Usage: ./run.sh [environment] [command]"
    echo ""
    echo "Environments:"
    echo "  dev     - Development environment with hot reload"
    echo "  prod    - Production environment"
    echo ""
    echo "Commands:"
    echo "  up      - Start containers (default)"
    echo "  down    - Stop containers"
    echo "  restart - Restart containers"
    echo "  logs    - Show logs"
    echo "  status  - Show container status"
    echo "  shell   - Enter canton-dev container"
    echo "  test    - Run tests"
    echo "  build   - Rebuild containers"
    echo ""
    echo "Examples:"
    echo "  ./run.sh dev         # Start dev environment"
    echo "  ./run.sh dev down    # Stop dev environment"
    echo "  ./run.sh prod up     # Start production"
    echo "  ./run.sh dev shell   # Enter dev container"
    echo "  ./run.sh dev logs    # View dev logs"
}

# Check if no arguments provided
if [ $# -eq 0 ]; then
    show_usage
    exit 1
fi

# Parse environment
ENV=$1
COMMAND=${2:-up}

# Set compose file based on environment
case $ENV in
    dev|development)
        COMPOSE_FILE="docker-compose.dev.yml"
        ENV_NAME="Development"
        ;;
    prod|production)
        COMPOSE_FILE="docker-compose.yml"
        ENV_NAME="Production"
        ;;
    help|--help|-h)
        show_usage
        exit 0
        ;;
    *)
        print_color "❌ Invalid environment: $ENV" "$RED"
        echo ""
        show_usage
        exit 1
        ;;
esac

# Check if .env file exists
if [ ! -f .env ]; then
    print_color "⚠️  No .env file found. Creating from template..." "$YELLOW"
    if [ -f .env.example ]; then
        cp .env.example .env
        print_color "📝 Created .env from template. Please edit it with your API keys!" "$YELLOW"
    fi
fi

# Execute command
case $COMMAND in
    up|start)
        print_color "🚀 Starting $ENV_NAME environment..." "$GREEN"
        docker compose -f $COMPOSE_FILE up -d
        
        # Show status after starting
        sleep 2
        docker compose -f $COMPOSE_FILE ps
        
        print_color "\n✅ $ENV_NAME environment started!" "$GREEN"
        
        # Show access URLs
        if [ "$ENV" = "dev" ] || [ "$ENV" = "development" ]; then
            echo ""
            print_color "📊 Access points:" "$BLUE"
            echo "  • Dashboard: http://localhost:8080"
            echo "  • Neo4j Browser: http://localhost:7474"
            echo "  • Credentials: neo4j/canton-password"
        fi
        ;;
        
    down|stop)
        print_color "🛑 Stopping $ENV_NAME environment..." "$YELLOW"
        docker compose -f $COMPOSE_FILE down
        print_color "✅ $ENV_NAME environment stopped!" "$GREEN"
        ;;
        
    restart)
        print_color "🔄 Restarting $ENV_NAME environment..." "$YELLOW"
        docker compose -f $COMPOSE_FILE restart
        print_color "✅ $ENV_NAME environment restarted!" "$GREEN"
        ;;
        
    logs|log)
        print_color "📋 Showing $ENV_NAME logs (Ctrl+C to exit)..." "$BLUE"
        docker compose -f $COMPOSE_FILE logs -f
        ;;
        
    status|ps)
        print_color "📊 $ENV_NAME environment status:" "$BLUE"
        docker compose -f $COMPOSE_FILE ps
        ;;
        
    shell|bash|exec)
        if [ "$ENV" = "dev" ] || [ "$ENV" = "development" ]; then
            print_color "🐚 Entering canton-dev container..." "$BLUE"
            docker compose -f $COMPOSE_FILE exec canton-dev bash
        else
            print_color "⚠️  Shell command only available in dev environment" "$YELLOW"
            exit 1
        fi
        ;;
        
    test)
        if [ "$ENV" = "dev" ] || [ "$ENV" = "development" ]; then
            print_color "🧪 Running tests..." "$BLUE"
            docker compose -f $COMPOSE_FILE exec canton-dev python scripts/test_graphiti_simple.py
        else
            print_color "⚠️  Test command only available in dev environment" "$YELLOW"
            exit 1
        fi
        ;;
        
    build|rebuild)
        print_color "🔨 Building $ENV_NAME containers..." "$YELLOW"
        docker compose -f $COMPOSE_FILE build --no-cache
        print_color "✅ Build complete!" "$GREEN"
        ;;
        
    *)
        print_color "❌ Invalid command: $COMMAND" "$RED"
        echo ""
        show_usage
        exit 1
        ;;
esac