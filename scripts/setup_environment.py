#!/usr/bin/env python3
"""Setup script to install dependencies and configure the environment."""

import os
import sys
import subprocess
from pathlib import Path

def main():
    print("🚀 Canton GPT Environment Setup")
    print("=" * 50)
    
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ is required")
        sys.exit(1)
    
    print(f"✅ Python {sys.version}")
    
    # Create virtual environment if it doesn't exist
    venv_path = project_root / "venv"
    if not venv_path.exists():
        print("\n📦 Creating virtual environment...")
        subprocess.run([sys.executable, "-m", "venv", "venv"], check=True)
        print("✅ Virtual environment created")
    else:
        print("✅ Virtual environment exists")
    
    # Determine pip path
    if os.name == 'nt':  # Windows
        pip_path = venv_path / "Scripts" / "pip"
        activate_cmd = f"venv\\Scripts\\activate"
    else:  # Unix/Mac
        pip_path = venv_path / "bin" / "pip"
        activate_cmd = "source venv/bin/activate"
    
    # Upgrade pip
    print("\n📦 Upgrading pip...")
    subprocess.run([str(pip_path), "install", "--upgrade", "pip"], check=True)
    
    # Install requirements
    print("\n📦 Installing requirements...")
    requirements_file = project_root / "requirements.txt"
    
    if requirements_file.exists():
        subprocess.run([str(pip_path), "install", "-r", "requirements.txt"], check=True)
        print("✅ Requirements installed")
    else:
        print("⚠️  requirements.txt not found, installing essential packages...")
        
        # Install essential packages
        essential_packages = [
            "fastapi",
            "uvicorn[standard]",
            "jinja2",
            "python-multipart",
            "websockets",
            "pyyaml",
            "requests",
            "beautifulsoup4",
            "dspy-ai",
            "openai",
            "python-dotenv",
            "aiofiles",
            "pandas",
            "numpy",
            "tqdm"
        ]
        
        for package in essential_packages:
            print(f"  Installing {package}...")
            subprocess.run([str(pip_path), "install", package], capture_output=True)
        
        print("✅ Essential packages installed")
    
    # Install optional PDF processing tools
    print("\n📄 Installing PDF processing tools (optional)...")
    pdf_tools = [
        "pdfplumber",
        "PyMuPDF",
        "pypdf2"
    ]
    
    for tool in pdf_tools:
        try:
            subprocess.run([str(pip_path), "install", tool], capture_output=True, check=True)
            print(f"  ✅ {tool} installed")
        except:
            print(f"  ⚠️  {tool} installation failed (optional)")
    
    # Create .env file if it doesn't exist
    env_file = project_root / ".env"
    if not env_file.exists():
        print("\n📝 Creating .env file...")
        env_example = project_root / ".env.example"
        
        if env_example.exists():
            import shutil
            shutil.copy(env_example, env_file)
            print("✅ .env file created from .env.example")
        else:
            with open(env_file, 'w') as f:
                f.write("""# Canton GPT Configuration

# Data Collection APIs
FIRECRAWL_API_KEY=your_firecrawl_api_key

# LLM APIs for Data Generation
OPENROUTER_API_KEY=your_openrouter_api_key
# Optional: Use OpenAI directly instead
# OPENAI_API_KEY=your_openai_api_key

# Your site URL (for OpenRouter)
YOUR_SITE_URL=http://localhost:8080

# Model training (optional)
# WANDB_API_KEY=your_wandb_api_key
# HF_TOKEN=your_huggingface_token
""")
            print("✅ .env file created")
        
        print("\n⚠️  Please edit .env and add your API keys:")
        print("   1. Get Firecrawl API key: https://www.firecrawl.dev/")
        print("   2. Get OpenRouter API key: https://openrouter.ai/keys")
    else:
        print("✅ .env file exists")
    
    # Create necessary directories
    print("\n📁 Creating project directories...")
    directories = [
        "data/raw/pdfs",
        "data/raw/web_content",
        "data/raw/code_examples",
        "data/raw/images",
        "data/processed/chunks",
        "data/processed/embeddings",
        "data/processed/training_sets",
        "data/processed/synthetic",
        "data/models/fine_tuned",
        "data/models/checkpoints",
        "logs"
    ]
    
    for dir_path in directories:
        Path(project_root / dir_path).mkdir(parents=True, exist_ok=True)
    
    print("✅ Directories created")
    
    print("\n" + "=" * 50)
    print("✅ Setup complete!")
    print("\n📋 Next steps:")
    print(f"1. Activate virtual environment: {activate_cmd}")
    print("2. Edit .env file with your API keys")
    print("3. Test OpenRouter: python scripts/test_openrouter.py")
    print("4. Start dashboard: python scripts/start_dashboard.py")
    print("5. Run pipeline: python scripts/run_example.py")
    print("\n💡 Dashboard will be available at: http://localhost:8080")

if __name__ == "__main__":
    main()