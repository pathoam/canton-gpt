#!/usr/bin/env python3
"""Start the Canton GPT monitoring dashboard."""

import os
import sys
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

if __name__ == "__main__":
    import uvicorn
    from monitoring.dashboard import app
    
    print("🚀 Starting Canton GPT Dashboard...")
    print("📊 Dashboard will be available at: http://localhost:8080")
    print("🔧 Monitor your data pipeline in real-time")
    print("\nPress Ctrl+C to stop the dashboard")
    
    try:
        uvicorn.run(
            app, 
            host="0.0.0.0", 
            port=8080,
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n👋 Dashboard stopped")
    except Exception as e:
        print(f"❌ Error starting dashboard: {e}")
        sys.exit(1)