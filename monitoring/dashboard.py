"""Web dashboard for monitoring Canton data ingestion pipeline."""

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
import json
import asyncio
from pathlib import Path
from typing import Dict, List, Optional
import time
import threading
from datetime import datetime
import glob
import os

from ingestion.pipelines.ingestion_pipeline import CantonIngestionPipeline
from rag_system.graph_rag.graphiti_canton_client import CantonGraphitiClient

app = FastAPI(title="Canton Data Pipeline Dashboard")

# Setup templates and static files
templates = Jinja2Templates(directory="monitoring/templates")
app.mount("/static", StaticFiles(directory="monitoring/static"), name="static")

# Global state
pipeline_status = {
    'is_running': False,
    'current_stage': '',
    'progress': 0,
    'start_time': None,
    'logs': [],
    'stats': {},
    'last_run_results': None
}

active_connections: List[WebSocket] = []

# Initialize Graphiti client
graphiti_client = None

class PipelineMonitor:
    """Monitor pipeline execution and broadcast updates."""
    
    def __init__(self):
        self.pipeline = None
        
    async def run_pipeline_async(self, config_path: str = "./ingestion/config/sources.yaml"):
        """Run pipeline in background thread and monitor progress."""
        global pipeline_status
        
        pipeline_status['is_running'] = True
        pipeline_status['current_stage'] = 'Initializing'
        pipeline_status['progress'] = 0
        pipeline_status['start_time'] = datetime.now()
        pipeline_status['logs'] = []
        
        await self.broadcast_status()
        
        def run_pipeline():
            try:
                self.pipeline = CantonIngestionPipeline(config_path)
                
                # Override print to capture logs
                original_print = print
                def monitored_print(*args, **kwargs):
                    message = ' '.join(str(arg) for arg in args)
                    pipeline_status['logs'].append({
                        'timestamp': datetime.now().isoformat(),
                        'message': message
                    })
                    # Keep only last 100 logs
                    if len(pipeline_status['logs']) > 100:
                        pipeline_status['logs'] = pipeline_status['logs'][-100:]
                    
                    original_print(*args, **kwargs)
                    
                    # Broadcast to websockets
                    asyncio.create_task(self.broadcast_status())
                
                # Temporarily replace print
                import builtins
                builtins.print = monitored_print
                
                # Update progress stages
                pipeline_status['current_stage'] = 'Web Scraping'
                pipeline_status['progress'] = 25
                
                # Run the pipeline
                result = self.pipeline.run_full_pipeline()
                
                # Restore original print
                builtins.print = original_print
                
                pipeline_status['is_running'] = False
                pipeline_status['current_stage'] = 'Completed'
                pipeline_status['progress'] = 100
                pipeline_status['last_run_results'] = result
                pipeline_status['stats'] = self.pipeline.get_pipeline_stats()
                
            except Exception as e:
                pipeline_status['is_running'] = False
                pipeline_status['current_stage'] = 'Error'
                pipeline_status['logs'].append({
                    'timestamp': datetime.now().isoformat(),
                    'message': f'ERROR: {str(e)}'
                })
                
            asyncio.create_task(self.broadcast_status())
        
        # Run in thread to avoid blocking
        thread = threading.Thread(target=run_pipeline)
        thread.start()
    
    async def broadcast_status(self):
        """Broadcast status updates to all connected websockets."""
        if active_connections:
            message = json.dumps(pipeline_status, default=str)
            disconnected = []
            
            for connection in active_connections:
                try:
                    await connection.send_text(message)
                except:
                    disconnected.append(connection)
            
            # Remove disconnected clients
            for conn in disconnected:
                active_connections.remove(conn)

monitor = PipelineMonitor()

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    # Get available datasets
    datasets = get_available_datasets()
    
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "status": pipeline_status,
        "datasets": datasets
    })

@app.get("/models", response_class=HTMLResponse)
async def model_config_page(request: Request):
    """Model configuration page."""
    return templates.TemplateResponse("model_config.html", {
        "request": request
    })

@app.get("/api/status")
async def get_status():
    """Get current pipeline status."""
    return JSONResponse(pipeline_status)

@app.post("/api/start-pipeline")
async def start_pipeline():
    """Start the data ingestion pipeline."""
    if pipeline_status['is_running']:
        return JSONResponse({"error": "Pipeline is already running"}, status_code=400)
    
    await monitor.run_pipeline_async()
    return JSONResponse({"message": "Pipeline started"})

@app.post("/api/stop-pipeline")
async def stop_pipeline():
    """Stop the running pipeline."""
    if not pipeline_status['is_running']:
        return JSONResponse({"error": "Pipeline is not running"}, status_code=400)
    
    # This is a simplified stop - in production you'd want proper cancellation
    pipeline_status['is_running'] = False
    pipeline_status['current_stage'] = 'Stopped'
    
    await monitor.broadcast_status()
    return JSONResponse({"message": "Pipeline stopped"})

@app.get("/api/datasets")
async def list_datasets():
    """List available training datasets."""
    datasets = get_available_datasets()
    return JSONResponse(datasets)

@app.get("/api/dataset/{dataset_name}")
async def get_dataset_details(dataset_name: str):
    """Get details about a specific dataset."""
    dataset_path = Path("./data/processed") / dataset_name
    
    if not dataset_path.exists():
        return JSONResponse({"error": "Dataset not found"}, status_code=404)
    
    try:
        with open(dataset_path, 'r', encoding='utf-8') as f:
            dataset = json.load(f)
        
        # Return metadata and sample examples
        return JSONResponse({
            "metadata": dataset.get("metadata", {}),
            "sample_examples": dataset.get("examples", [])[:5],  # First 5 examples
            "total_size": len(dataset.get("examples", []))
        })
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/logs")
async def get_logs():
    """Get recent pipeline logs."""
    return JSONResponse(pipeline_status.get('logs', []))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await websocket.accept()
    active_connections.append(websocket)
    
    try:
        # Send initial status
        await websocket.send_text(json.dumps(pipeline_status, default=str))
        
        # Keep connection alive
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        active_connections.remove(websocket)

@app.post("/api/config/sources")
async def update_sources_config(sources_config: dict):
    """Update the sources configuration."""
    try:
        config_path = Path("./ingestion/config/sources.yaml")
        
        import yaml
        with open(config_path, 'w') as f:
            yaml.dump(sources_config, f, default_flow_style=False)
        
        return JSONResponse({"message": "Configuration updated successfully"})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.post("/api/config/models")
async def update_model_config(model_config: dict):
    """Update the model configuration."""
    try:
        config_path = Path("./ingestion/config/model_config.json")
        config_path.parent.mkdir(exist_ok=True)
        
        with open(config_path, 'w') as f:
            json.dump(model_config, f, indent=2)
        
        return JSONResponse({"message": "Model configuration updated successfully"})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/openrouter/models")
async def get_openrouter_models():
    """Fetch available models from OpenRouter API."""
    import httpx
    
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return JSONResponse({"error": "OPENROUTER_API_KEY not set"}, status_code=400)
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": os.getenv("YOUR_SITE_URL", "http://localhost:8080"),
                    "X-Title": "Canton GPT"
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                # Format models for frontend
                models = []
                for model in data.get("data", []):
                    models.append({
                        "id": model["id"],
                        "name": model.get("name", model["id"]),
                        "description": model.get("description", ""),
                        "context_length": model.get("context_length", 0),
                        "pricing": model.get("pricing", {}),
                        "architecture": model.get("architecture", {})
                    })
                
                # Sort by model ID for easier finding
                models.sort(key=lambda x: x["id"])
                return JSONResponse({"models": models})
            else:
                return JSONResponse({"error": f"OpenRouter API error: {response.status_code}"}, status_code=500)
                
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/config/models")
async def get_model_config():
    """Get current model configuration."""
    try:
        config_path = Path("./ingestion/config/model_config.json")
        
        if config_path.exists():
            with open(config_path, 'r') as f:
                config = json.load(f)
        else:
            # Default configuration - empty palette
            config = {
                "modelPalette": [],
                "models": [],  # Backward compatibility
                "taskConfig": {
                    "document_processing": "",
                    "question_generation": "",
                    "code_explanation": "",
                    "concept_extraction": "",
                    "tutorial_generation": ""
                },
                "settings": {
                    "maxCostPerRun": 10.0,
                    "temperature": 0.7,
                    "maxTokens": 2000,
                    "batchSize": 10
                }
            }
        
        return JSONResponse(config)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.post("/api/test-models")
async def test_models(test_config: dict):
    """Test model configuration with sample prompts."""
    try:
        from ingestion.processors.openrouter_client import OpenRouterClient
        
        client = OpenRouterClient()
        results = {}
        
        # Test each configured model
        for task, model_id in test_config.get('taskConfig', {}).items():
            if model_id:
                test_prompt = f"Test prompt for {task}: What is Canton?"
                result = client.complete(test_prompt, model=model_id, max_tokens=50)
                
                results[task] = {
                    "model": model_id,
                    "success": result.get('success', False),
                    "response": result.get('content', '')[:100] if result.get('success') else result.get('error', 'Failed')
                }
        
        return JSONResponse(results)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/config/sources")
async def get_sources_config():
    """Get current sources configuration."""
    try:
        config_path = Path("./ingestion/config/sources.yaml")
        
        import yaml
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        return JSONResponse(config)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.post("/api/graphiti/initialize")
async def initialize_graphiti():
    """Initialize Graphiti client and database schema."""
    global graphiti_client
    
    try:
        # Get Neo4j connection from environment or use defaults
        neo4j_uri = os.getenv("NEO4J_URI", "bolt://neo4j:7687")
        neo4j_user = os.getenv("NEO4J_USER", "neo4j")
        neo4j_password = os.getenv("NEO4J_PASSWORD", "canton-password")
        openai_key = os.getenv("OPENAI_API_KEY")
        
        if not openai_key:
            return JSONResponse({"error": "OPENAI_API_KEY not set (required for Graphiti)"}, status_code=400)
        
        # Initialize client
        graphiti_client = CantonGraphitiClient(
            neo4j_uri=neo4j_uri,
            neo4j_user=neo4j_user,
            neo4j_password=neo4j_password,
            openrouter_api_key=None,
            use_openrouter=False
        )
        
        # Initialize database schema
        await graphiti_client.initialize()
        
        return JSONResponse({"message": "Graphiti initialized successfully"})
        
    except Exception as e:
        return JSONResponse({"error": f"Failed to initialize Graphiti: {str(e)}"}, status_code=500)

@app.post("/api/graphiti/add-episode")
async def add_graphiti_episode(episode_data: dict):
    """Add an episode to the Graphiti knowledge graph."""
    global graphiti_client
    
    if not graphiti_client:
        return JSONResponse({"error": "Graphiti not initialized"}, status_code=400)
    
    try:
        result = await graphiti_client.add_canton_episode(
            content=episode_data.get("content", ""),
            source_id=episode_data.get("source_id", ""),
            metadata=episode_data.get("metadata", {})
        )
        return JSONResponse(result)
        
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/graphiti/search")
async def search_graphiti(query: str, limit: int = 10):
    """Search the Graphiti knowledge graph."""
    global graphiti_client
    
    if not graphiti_client:
        return JSONResponse({"error": "Graphiti not initialized"}, status_code=400)
    
    try:
        results = await graphiti_client.search_canton_context(
            query=query,
            limit=limit
        )
        return JSONResponse({"results": results, "count": len(results)})
        
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/graphiti/status")
async def get_graphiti_status():
    """Get Graphiti initialization status."""
    global graphiti_client
    
    return JSONResponse({
        "initialized": graphiti_client is not None,
        "neo4j_uri": os.getenv("NEO4J_URI", "bolt://neo4j:7687"),
        "has_openai_key": bool(os.getenv("OPENAI_API_KEY"))
    })

def get_available_datasets() -> List[Dict]:
    """Get list of available training datasets."""
    datasets = []
    data_dir = Path("./data/processed")
    
    if data_dir.exists():
        for file_path in data_dir.glob("canton_training_dataset_*.json"):
            try:
                stat = file_path.stat()
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                datasets.append({
                    "name": file_path.name,
                    "path": str(file_path),
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "examples_count": data.get("metadata", {}).get("total_examples", 0),
                    "sources_count": len(data.get("metadata", {}).get("sources", []))
                })
            except Exception as e:
                print(f"Error reading dataset {file_path}: {e}")
                continue
    
    # Sort by modification time (newest first)
    datasets.sort(key=lambda x: x["modified"], reverse=True)
    return datasets

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)