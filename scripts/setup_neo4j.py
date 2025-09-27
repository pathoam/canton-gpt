#!/usr/bin/env python3
"""Setup script for Neo4j database (local or Docker)."""

import os
import sys
import subprocess
import time
from pathlib import Path

def main():
    print("🗄️  Neo4j Setup for Canton GPT")
    print("=" * 40)
    
    print("Choose your Neo4j setup option:")
    print("1. Docker (recommended - easy setup)")
    print("2. Local installation")
    print("3. Use existing Neo4j instance")
    
    choice = input("Enter choice (1-3): ").strip()
    
    if choice == "1":
        setup_docker_neo4j()
    elif choice == "2":
        setup_local_neo4j()
    elif choice == "3":
        setup_existing_neo4j()
    else:
        print("❌ Invalid choice")
        sys.exit(1)

def setup_docker_neo4j():
    """Set up Neo4j using Docker."""
    print("\n🐳 Setting up Neo4j with Docker...")
    
    # Check if Docker is available
    try:
        subprocess.run(["docker", "--version"], capture_output=True, check=True)
        print("✅ Docker is available")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ Docker not found. Please install Docker first:")
        print("   https://docs.docker.com/get-docker/")
        return
    
    # Create docker-compose.yml for Neo4j
    docker_compose_content = """version: '3.8'

services:
  neo4j:
    image: neo4j:5.13-community
    container_name: canton-neo4j
    ports:
      - "7474:7474"  # HTTP
      - "7687:7687"  # Bolt
    environment:
      - NEO4J_AUTH=neo4j/canton-password
      - NEO4J_PLUGINS=["apoc"]
      - NEO4J_dbms_security_procedures_unrestricted=apoc.*
      - NEO4J_dbms_memory_heap_initial__size=512m
      - NEO4J_dbms_memory_heap_max__size=2G
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
      - neo4j_import:/var/lib/neo4j/import
      - neo4j_plugins:/plugins
    restart: unless-stopped

volumes:
  neo4j_data:
  neo4j_logs:
  neo4j_import:
  neo4j_plugins:
"""
    
    # Write docker-compose.yml
    compose_file = Path("docker-compose.neo4j.yml")
    with open(compose_file, 'w') as f:
        f.write(docker_compose_content)
    
    print(f"✅ Created {compose_file}")
    
    # Start Neo4j
    print("\n🚀 Starting Neo4j container...")
    try:
        subprocess.run([
            "docker", "compose", "-f", "docker-compose.neo4j.yml", "up", "-d"
        ], check=True)
        
        print("✅ Neo4j container started")
        print("\n⏳ Waiting for Neo4j to be ready...")
        
        # Wait for Neo4j to be ready
        for i in range(30):
            try:
                result = subprocess.run([
                    "docker", "exec", "canton-neo4j", 
                    "cypher-shell", "-u", "neo4j", "-p", "canton-password",
                    "RETURN 1"
                ], capture_output=True, text=True)
                
                if result.returncode == 0:
                    print("✅ Neo4j is ready!")
                    break
            except:
                pass
            
            time.sleep(2)
            print(f"   Waiting... ({i+1}/30)")
        else:
            print("⚠️  Neo4j may still be starting up")
        
        # Update .env file
        update_env_file({
            "NEO4J_URI": "bolt://localhost:7687",
            "NEO4J_USER": "neo4j", 
            "NEO4J_PASSWORD": "canton-password"
        })
        
        print("\n✅ Neo4j setup complete!")
        print("🌐 Neo4j Browser: http://localhost:7474")
        print("🔑 Username: neo4j")
        print("🔑 Password: canton-password")
        print("\n💡 To stop: docker compose -f docker-compose.neo4j.yml down")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to start Neo4j: {e}")

def setup_local_neo4j():
    """Instructions for local Neo4j installation."""
    print("\n🏠 Local Neo4j Installation")
    print("Please install Neo4j manually:")
    print("\n1. Download Neo4j Community Edition:")
    print("   https://neo4j.com/download/")
    print("\n2. Install and start Neo4j")
    print("\n3. Set password for 'neo4j' user")
    print("\n4. Enable APOC plugin if needed")
    
    neo4j_uri = input("\nEnter Neo4j URI (default: bolt://localhost:7687): ").strip()
    if not neo4j_uri:
        neo4j_uri = "bolt://localhost:7687"
    
    neo4j_user = input("Enter Neo4j username (default: neo4j): ").strip()
    if not neo4j_user:
        neo4j_user = "neo4j"
    
    neo4j_password = input("Enter Neo4j password: ").strip()
    if not neo4j_password:
        print("❌ Password is required")
        return
    
    update_env_file({
        "NEO4J_URI": neo4j_uri,
        "NEO4J_USER": neo4j_user,
        "NEO4J_PASSWORD": neo4j_password
    })
    
    print("✅ Neo4j configuration saved to .env")

def setup_existing_neo4j():
    """Configure existing Neo4j instance."""
    print("\n🔗 Existing Neo4j Configuration")
    
    neo4j_uri = input("Enter Neo4j URI: ").strip()
    neo4j_user = input("Enter Neo4j username: ").strip()
    neo4j_password = input("Enter Neo4j password: ").strip()
    
    if not all([neo4j_uri, neo4j_user, neo4j_password]):
        print("❌ All fields are required")
        return
    
    update_env_file({
        "NEO4J_URI": neo4j_uri,
        "NEO4J_USER": neo4j_user,
        "NEO4J_PASSWORD": neo4j_password
    })
    
    print("✅ Neo4j configuration saved to .env")

def update_env_file(neo4j_config):
    """Update .env file with Neo4j configuration."""
    env_file = Path(".env")
    
    # Read existing .env content
    lines = []
    if env_file.exists():
        with open(env_file, 'r') as f:
            lines = f.readlines()
    
    # Update Neo4j settings
    neo4j_keys = set(neo4j_config.keys())
    updated_keys = set()
    
    # Update existing lines
    for i, line in enumerate(lines):
        if '=' in line:
            key = line.split('=', 1)[0].strip()
            if key in neo4j_keys:
                lines[i] = f"{key}={neo4j_config[key]}\n"
                updated_keys.add(key)
    
    # Add new lines for missing keys
    for key in neo4j_keys - updated_keys:
        lines.append(f"{key}={neo4j_config[key]}\n")
    
    # Write back to .env
    with open(env_file, 'w') as f:
        f.writelines(lines)

def test_neo4j_connection():
    """Test Neo4j connection."""
    print("\n🔍 Testing Neo4j connection...")
    
    try:
        from neo4j import GraphDatabase
        import os
        
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD")
        
        if not password:
            print("❌ NEO4J_PASSWORD not set in environment")
            return False
        
        driver = GraphDatabase.driver(uri, auth=(user, password))
        
        with driver.session() as session:
            result = session.run("RETURN 1 as test")
            test_value = result.single()["test"]
            
            if test_value == 1:
                print("✅ Neo4j connection successful!")
                
                # Test APOC if available
                try:
                    session.run("RETURN apoc.version()")
                    print("✅ APOC plugin available")
                except:
                    print("⚠️  APOC plugin not available (optional)")
                
                return True
        
        driver.close()
        
    except ImportError:
        print("❌ neo4j Python driver not installed")
        print("   Install with: pip install neo4j")
        return False
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False

if __name__ == "__main__":
    main()
    
    # Test connection if environment is set up
    if os.getenv("NEO4J_PASSWORD"):
        test_neo4j_connection()
    
    print("\n💡 Next steps:")
    print("1. Test Graphiti connection: python scripts/test_graphiti.py")
    print("2. Run data ingestion with graph building")
    print("3. Use graph context for better synthetic data generation")