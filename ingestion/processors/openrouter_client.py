"""OpenRouter client for flexible model access."""

import os
import requests
from typing import Dict, List, Optional, Any
import json
from pathlib import Path
import yaml
import time

class OpenRouterClient:
    """Client for OpenRouter API with multiple model support."""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        if not self.api_key:
            raise ValueError("OpenRouter API key required. Get one at https://openrouter.ai/keys")
        
        self.api_base = "https://openrouter.ai/api/v1"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": os.getenv("YOUR_SITE_URL", "http://localhost:8080"),
            "X-Title": "Canton GPT Data Generator",
            "Content-Type": "application/json"
        }
        
        # Load model configuration
        config_path = Path(__file__).parent.parent / "config" / "models.yaml"
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.total_cost = 0.0
        self.request_count = 0
    
    def list_available_models(self) -> List[Dict]:
        """Get list of all available models from OpenRouter."""
        try:
            response = requests.get(
                f"{self.api_base}/models",
                headers=self.headers
            )
            response.raise_for_status()
            
            models = response.json()
            return models.get('data', [])
            
        except Exception as e:
            print(f"Error fetching models: {e}")
            return []
    
    def complete(
        self, 
        prompt: str, 
        model: str = "anthropic/claude-3-haiku-20240307",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        **kwargs
    ) -> Dict:
        """Send completion request to OpenRouter."""
        
        payload = {
            "model": model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            **kwargs
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/chat/completions",
                headers=self.headers,
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            
            # Track costs
            if 'usage' in result:
                self._track_cost(model, result['usage'])
            
            self.request_count += 1
            
            return {
                'success': True,
                'content': result['choices'][0]['message']['content'],
                'model': model,
                'usage': result.get('usage', {})
            }
            
        except requests.exceptions.HTTPError as e:
            return {
                'success': False,
                'error': f"HTTP error: {e}",
                'status_code': e.response.status_code
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def complete_batch(
        self,
        prompts: List[str],
        model: str = "anthropic/claude-3-haiku-20240307",
        max_concurrent: int = 3,
        **kwargs
    ) -> List[Dict]:
        """Process multiple prompts in parallel."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        results = []
        
        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            # Submit all tasks
            future_to_prompt = {
                executor.submit(self.complete, prompt, model, **kwargs): prompt
                for prompt in prompts
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_prompt):
                prompt = future_to_prompt[future]
                try:
                    result = future.result(timeout=60)
                    results.append(result)
                except Exception as e:
                    results.append({
                        'success': False,
                        'error': str(e),
                        'prompt': prompt[:100]
                    })
                
                # Rate limiting
                time.sleep(0.1)  # Small delay between requests
        
        return results
    
    def _track_cost(self, model: str, usage: Dict):
        """Track API usage costs."""
        # Get cost per token from config
        model_costs = {
            "anthropic/claude-3-haiku-20240307": 0.00025 / 1000,
            "anthropic/claude-3-sonnet-20240229": 0.003 / 1000,
            "anthropic/claude-3-opus-20240229": 0.015 / 1000,
            "openai/gpt-4-turbo-preview": 0.01 / 1000,
            "openai/gpt-3.5-turbo": 0.0005 / 1000,
            "mistralai/mixtral-8x7b-instruct": 0.00024 / 1000,
            "meta-llama/llama-3.1-70b-instruct": 0.0008 / 1000,
        }
        
        cost_per_token = model_costs.get(model, 0.001 / 1000)  # Default cost
        
        input_tokens = usage.get('prompt_tokens', 0)
        output_tokens = usage.get('completion_tokens', 0)
        
        # Most models charge more for output tokens
        input_cost = input_tokens * cost_per_token
        output_cost = output_tokens * cost_per_token * 2  # 2x for output
        
        self.total_cost += input_cost + output_cost
    
    def get_stats(self) -> Dict:
        """Get usage statistics."""
        return {
            'total_requests': self.request_count,
            'total_cost': round(self.total_cost, 4),
            'average_cost_per_request': round(self.total_cost / max(1, self.request_count), 4)
        }
    
    def test_connection(self) -> bool:
        """Test if API key is valid and working."""
        try:
            result = self.complete(
                "Say 'Hello, Canton!' in 5 words or less.",
                model="anthropic/claude-3-haiku-20240307",
                max_tokens=20
            )
            
            if result.get('success'):
                print(f"✅ OpenRouter connection successful!")
                print(f"   Response: {result.get('content', '')}")
                return True
            else:
                print(f"❌ OpenRouter connection failed: {result.get('error')}")
                return False
                
        except Exception as e:
            print(f"❌ OpenRouter connection error: {e}")
            return False
    
    def select_model_for_task(self, task_type: str) -> str:
        """Select the best model for a specific task based on config."""
        model_selection = self.config['dspy_config']['model_selection']
        tier = model_selection.get(task_type, 'fast')
        
        # Get first model from the tier
        models = self.config['openrouter']['models'][tier]
        if models:
            return models[0]['model']
        
        # Fallback to default
        return "anthropic/claude-3-haiku-20240307"


# Convenience function for testing
def test_openrouter():
    """Test OpenRouter connection and list available models."""
    client = OpenRouterClient()
    
    print("🔍 Testing OpenRouter connection...")
    if client.test_connection():
        print("\n📋 Fetching available models...")
        models = client.list_available_models()
        
        if models:
            print(f"\n✅ Found {len(models)} available models")
            print("\nPopular models for data generation:")
            
            popular = [
                "anthropic/claude-3-haiku-20240307",
                "openai/gpt-3.5-turbo",
                "mistralai/mixtral-8x7b-instruct",
                "meta-llama/llama-3.1-70b-instruct"
            ]
            
            for model in models[:10]:  # Show first 10
                model_id = model.get('id', 'Unknown')
                if any(p in model_id for p in popular):
                    pricing = model.get('pricing', {})
                    print(f"  - {model_id}")
                    print(f"    Context: {model.get('context_length', 'N/A')} tokens")
                    print(f"    Price: ${pricing.get('prompt', 0)*1000:.4f}/1K input, ${pricing.get('completion', 0)*1000:.4f}/1K output")
        
        stats = client.get_stats()
        print(f"\n📊 Usage stats: {stats}")
    
    else:
        print("\n❌ Please check your OPENROUTER_API_KEY environment variable")
        print("   Get a key at: https://openrouter.ai/keys")


if __name__ == "__main__":
    test_openrouter()