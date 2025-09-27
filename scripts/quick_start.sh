#!/bin/bash
# Quick start script for Canton GPT

echo "🚀 Canton GPT Quick Start"
echo "========================="

# Check if we're in the right directory
if [ ! -f "design.md" ]; then
    echo "❌ Please run this script from the canton-gpt directory"
    exit 1
fi

# Set up environment
echo "📦 Setting up environment..."
python3 scripts/setup_environment.py

# Check if setup was successful
if [ $? -ne 0 ]; then
    echo "❌ Environment setup failed"
    exit 1
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "📋 Next steps:"
echo "1. Activate virtual environment:"
echo "   source venv/bin/activate"
echo ""
echo "2. Edit .env file with your API keys:"
echo "   nano .env"
echo ""
echo "3. Test OpenRouter connection:"
echo "   python scripts/test_openrouter.py"
echo ""
echo "4. Start the dashboard:"
echo "   python scripts/start_dashboard.py"
echo ""
echo "🌐 Dashboard will be at: http://localhost:8080"