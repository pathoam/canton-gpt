#!/usr/bin/env python3
"""Example script to run the Canton data ingestion pipeline."""

import os
import sys
from pathlib import Path
import json

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def main():
    print("🚀 Canton GPT Data Pipeline Example")
    print("=" * 50)
    
    # Check if we're in the right directory
    if not (project_root / "ingestion").exists():
        print("❌ Error: Run this script from the canton-gpt directory")
        sys.exit(1)
    
    print("📂 Current directory:", project_root)
    print("📋 Available options:")
    print("  1. Run data ingestion pipeline")
    print("  2. Start monitoring dashboard")
    print("  3. Show pipeline status")
    print("  4. List available datasets")
    print("  5. Show configuration")
    
    try:
        choice = input("\n🤔 What would you like to do? (1-5): ").strip()
        
        if choice == "1":
            run_pipeline()
        elif choice == "2":
            start_dashboard()
        elif choice == "3":
            show_status()
        elif choice == "4":
            list_datasets()
        elif choice == "5":
            show_config()
        else:
            print("❌ Invalid choice. Please select 1-5.")
            
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Error: {e}")

def run_pipeline():
    """Run the complete data ingestion pipeline."""
    print("\n🔄 Starting data ingestion pipeline...")
    
    try:
        from ingestion.pipelines.ingestion_pipeline import run_canton_ingestion
        
        # Check for required environment variables
        missing_env = []
        if not os.getenv("FIRECRAWL_API_KEY"):
            missing_env.append("FIRECRAWL_API_KEY")
        
        # Need either OpenRouter or OpenAI for DSPy
        if not os.getenv("OPENROUTER_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            missing_env.append("OPENROUTER_API_KEY (or OPENAI_API_KEY)")
        
        if missing_env:
            print("⚠️  Missing environment variables:")
            for var in missing_env:
                print(f"   - {var}")
            print("📝 Please set these in your .env file or environment")
            return
        
        # Run the pipeline
        print("🚀 Pipeline started... This may take a while")
        result = run_canton_ingestion()
        
        if result.get('success'):
            print(f"✅ Pipeline completed successfully!")
            print(f"⏱️  Total time: {result['elapsed_time']:.2f} seconds")
            
            stats = result['results']
            print(f"📊 Results:")
            print(f"   - Web sources scraped: {len(stats.get('web_scraping', []))}")
            print(f"   - PDFs processed: {len(stats.get('pdf_processing', []))}")
            print(f"   - Training examples generated: {result['final_dataset']['metadata']['total_examples']}")
            print(f"   - Errors: {len(stats.get('errors', []))}")
            
        else:
            print("❌ Pipeline failed")
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("💡 Make sure you've installed the requirements: pip install -r requirements.txt")
    except Exception as e:
        print(f"❌ Pipeline error: {e}")

def start_dashboard():
    """Start the monitoring dashboard."""
    print("\n🖥️  Starting monitoring dashboard...")
    print("📊 Dashboard will be available at: http://localhost:8080")
    print("🔧 Use this to monitor your pipeline in real-time")
    print("\nPress Ctrl+C to stop the dashboard")
    
    try:
        from monitoring.dashboard import app
        import uvicorn
        
        uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("💡 Make sure you've installed the requirements: pip install -r requirements.txt")
    except Exception as e:
        print(f"❌ Dashboard error: {e}")

def show_status():
    """Show current pipeline status."""
    print("\n📈 Pipeline Status")
    print("-" * 30)
    
    # Check for data directories
    data_dir = project_root / "data"
    if data_dir.exists():
        raw_dir = data_dir / "raw"
        processed_dir = data_dir / "processed"
        
        print(f"📁 Data directory: {data_dir}")
        print(f"   - Raw data: {len(list(raw_dir.glob('**/*'))) if raw_dir.exists() else 0} files")
        print(f"   - Processed data: {len(list(processed_dir.glob('*.json'))) if processed_dir.exists() else 0} files")
    else:
        print("📁 No data directory found - pipeline not run yet")
    
    # Check for recent datasets
    processed_dir = project_root / "data" / "processed"
    if processed_dir.exists():
        datasets = list(processed_dir.glob("canton_training_dataset_*.json"))
        if datasets:
            latest = max(datasets, key=lambda x: x.stat().st_mtime)
            print(f"📚 Latest dataset: {latest.name}")
            print(f"   - Modified: {latest.stat().st_mtime}")
            print(f"   - Size: {latest.stat().st_size / 1024:.1f} KB")
        else:
            print("📚 No training datasets found")

def list_datasets():
    """List all available training datasets."""
    print("\n📚 Available Training Datasets")
    print("-" * 40)
    
    processed_dir = project_root / "data" / "processed"
    if not processed_dir.exists():
        print("📁 No processed data directory found")
        return
    
    datasets = list(processed_dir.glob("canton_training_dataset_*.json"))
    if not datasets:
        print("📄 No training datasets found")
        return
    
    for dataset in sorted(datasets, key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            with open(dataset, 'r') as f:
                data = json.load(f)
            
            metadata = data.get('metadata', {})
            print(f"📄 {dataset.name}")
            print(f"   - Examples: {metadata.get('total_examples', 0)}")
            print(f"   - Sources: {len(metadata.get('sources', []))}")
            print(f"   - Types: {metadata.get('example_types', {})}")
            print(f"   - Size: {dataset.stat().st_size / 1024:.1f} KB")
            print()
            
        except Exception as e:
            print(f"❌ Error reading {dataset.name}: {e}")

def show_config():
    """Show current configuration."""
    print("\n⚙️  Configuration")
    print("-" * 20)
    
    config_file = project_root / "ingestion" / "config" / "sources.yaml"
    if config_file.exists():
        print(f"📄 Config file: {config_file}")
        try:
            import yaml
            with open(config_file, 'r') as f:
                config = yaml.safe_load(f)
            
            canton_sources = config.get('canton_sources', {})
            web_urls = canton_sources.get('web_urls', [])
            pdf_files = canton_sources.get('pdf_files', [])
            
            print(f"🌐 Web URLs configured: {len(web_urls)}")
            for url in web_urls:
                print(f"   - {url.get('url', 'Unknown')}")
            
            print(f"📄 PDF files configured: {len(pdf_files)}")
            for pdf in pdf_files:
                print(f"   - {pdf.get('path', 'Unknown')}")
                
        except Exception as e:
            print(f"❌ Error reading config: {e}")
    else:
        print("❌ Configuration file not found")
    
    # Check environment variables
    print("\n🔑 Environment Variables:")
    env_vars = ["FIRECRAWL_API_KEY", "OPENAI_API_KEY", "WANDB_API_KEY", "HF_TOKEN"]
    for var in env_vars:
        value = os.getenv(var)
        if value:
            print(f"   ✅ {var}: Set (***{value[-4:]})")
        else:
            print(f"   ❌ {var}: Not set")

if __name__ == "__main__":
    main()