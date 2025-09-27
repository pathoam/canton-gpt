"""Main ingestion pipeline that orchestrates data collection and processing."""

import yaml
import json
from pathlib import Path
from typing import Dict, List, Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor
import time

from ..crawlers.firecrawl_client import FirecrawlClient
from ..crawlers.pdf_extractor import PDFExtractor
from ..processors.dspy_data_generator import DSPyDataGenerator

class CantonIngestionPipeline:
    """Main pipeline for collecting and processing Canton training data."""
    
    def __init__(self, config_path: str = "./ingestion/config/sources.yaml"):
        self.config_path = Path(config_path)
        self.config = self._load_config()
        
        # Initialize components
        self.firecrawl_client = FirecrawlClient()
        self.pdf_extractor = PDFExtractor()
        self.dspy_generator = DSPyDataGenerator()
        
        # Output directories
        self.output_dir = Path("./data/processed")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.results = {
            'web_scraping': [],
            'pdf_processing': [],
            'synthetic_data': [],
            'errors': []
        }
    
    def _load_config(self) -> Dict:
        """Load configuration from YAML file."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def run_full_pipeline(self, max_workers: int = 3) -> Dict:
        """Run the complete ingestion pipeline."""
        print("🚀 Starting Canton Data Ingestion Pipeline")
        start_time = time.time()
        
        # Step 1: Web scraping
        print("\n📡 Step 1: Web scraping...")
        self._scrape_web_sources(max_workers=max_workers)
        
        # Step 2: PDF processing
        print("\n📄 Step 2: PDF processing...")
        self._process_pdf_sources()
        
        # Step 3: Synthetic data generation
        print("\n🧠 Step 3: Generating synthetic training data...")
        self._generate_synthetic_data()
        
        # Step 4: Create final dataset
        print("\n📚 Step 4: Creating final training dataset...")
        final_dataset = self._create_final_dataset()
        
        # Save results
        self._save_pipeline_results()
        
        elapsed_time = time.time() - start_time
        print(f"\n✅ Pipeline completed in {elapsed_time:.2f} seconds")
        print(f"📊 Generated {final_dataset['metadata']['total_examples']} training examples")
        
        return {
            'success': True,
            'elapsed_time': elapsed_time,
            'results': self.results,
            'final_dataset': final_dataset
        }
    
    def _scrape_web_sources(self, max_workers: int = 3):
        """Scrape all web sources from configuration."""
        web_urls = self.config.get('canton_sources', {}).get('web_urls', [])
        
        if not web_urls:
            print("No web URLs configured for scraping")
            return
        
        print(f"Scraping {len(web_urls)} web sources...")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []
            
            for url_config in web_urls:
                url = url_config['url']
                future = executor.submit(self._scrape_single_url, url_config)
                futures.append(future)
            
            for future in futures:
                try:
                    result = future.result(timeout=300)  # 5 minute timeout per URL
                    if result.get('success'):
                        self.results['web_scraping'].append(result)
                        print(f"✅ Scraped: {result['url']}")
                    else:
                        self.results['errors'].append(result)
                        print(f"❌ Failed: {result.get('url', 'Unknown')}")
                except Exception as e:
                    error_result = {'error': str(e), 'type': 'web_scraping_timeout'}
                    self.results['errors'].append(error_result)
                    print(f"❌ Timeout/Error: {str(e)}")
    
    def _scrape_single_url(self, url_config: Dict) -> Dict:
        """Scrape a single URL with configuration."""
        url = url_config['url']
        options = {
            'onlyMainContent': True,
            'waitFor': 3000,
            'formats': ['markdown']
        }
        
        # Add depth-based crawling if specified
        if url_config.get('scrape_depth', 1) > 1:
            options['crawl'] = {
                'depth': url_config['scrape_depth'],
                'limit': 10  # Limit pages per site
            }
        
        return self.firecrawl_client.scrape_url(url, options)
    
    def _process_pdf_sources(self):
        """Process all PDF sources from configuration."""
        pdf_files = self.config.get('canton_sources', {}).get('pdf_files', [])
        
        if not pdf_files:
            print("No PDF files configured for processing")
            return
        
        print(f"Processing {len(pdf_files)} PDF files...")
        
        for pdf_config in pdf_files:
            pdf_path = pdf_config['path']
            print(f"Processing: {pdf_path}")
            
            try:
                result = self.pdf_extractor.extract_pdf(pdf_path)
                if result.get('success'):
                    self.results['pdf_processing'].append(result)
                    print(f"✅ Processed: {pdf_path}")
                else:
                    self.results['errors'].append(result)
                    print(f"❌ Failed: {pdf_path}")
            except Exception as e:
                error_result = {
                    'error': str(e),
                    'type': 'pdf_processing',
                    'file': pdf_path
                }
                self.results['errors'].append(error_result)
                print(f"❌ Error processing {pdf_path}: {str(e)}")
    
    def _generate_synthetic_data(self):
        """Generate synthetic training data from all processed content."""
        all_content = []
        
        # Collect web scraping results
        for web_result in self.results['web_scraping']:
            if web_result.get('success'):
                all_content.append({
                    'type': 'web',
                    'source': web_result.get('url', ''),
                    'content': web_result.get('markdown', ''),
                    'code_blocks': self._extract_code_from_markdown(web_result.get('markdown', '')),
                    'images': web_result.get('images', [])
                })
        
        # Collect PDF processing results
        for pdf_result in self.results['pdf_processing']:
            if pdf_result.get('success'):
                all_content.append({
                    'type': 'pdf',
                    'source': pdf_result.get('filename', ''),
                    'content': pdf_result.get('content', ''),
                    'code_blocks': self._extract_code_from_text(pdf_result.get('content', '')),
                    'method': pdf_result.get('method', 'unknown')
                })
        
        print(f"Generating synthetic data from {len(all_content)} sources...")
        
        # Process each content source with DSPy
        for i, content_item in enumerate(all_content):
            print(f"Processing source {i+1}/{len(all_content)}: {content_item['source']}")
            
            try:
                synthetic_result = self.dspy_generator.process_scraped_data(content_item)
                self.results['synthetic_data'].append(synthetic_result)
                
                num_examples = synthetic_result.get('total_examples', 0)
                print(f"✅ Generated {num_examples} training examples")
                
            except Exception as e:
                error_result = {
                    'error': str(e),
                    'type': 'synthetic_generation',
                    'source': content_item.get('source', 'unknown')
                }
                self.results['errors'].append(error_result)
                print(f"❌ Error generating synthetic data: {str(e)}")
    
    def _extract_code_from_markdown(self, markdown: str) -> List[Dict]:
        """Extract code blocks from markdown content."""
        import re
        
        code_blocks = []
        pattern = r'```(\w+)?\n(.*?)\n```'
        matches = re.finditer(pattern, markdown, re.DOTALL)
        
        for match in matches:
            language = match.group(1) or 'text'
            code = match.group(2).strip()
            
            if len(code) > 10:
                code_blocks.append({
                    'language': language,
                    'code': code
                })
        
        return code_blocks
    
    def _extract_code_from_text(self, text: str) -> List[Dict]:
        """Extract code-like content from plain text."""
        # Simple heuristic for code detection
        lines = text.split('\n')
        code_blocks = []
        current_block = []
        in_code = False
        
        for line in lines:
            # Detect code-like patterns
            if any(pattern in line for pattern in ['def ', 'class ', 'import ', 'function ', '{', '}', '=>']):
                if not in_code:
                    in_code = True
                    current_block = [line]
                else:
                    current_block.append(line)
            elif in_code and (line.strip() == '' or line.startswith('  ') or line.startswith('\t')):
                current_block.append(line)
            else:
                if in_code and len(current_block) > 2:
                    code_blocks.append({
                        'language': 'auto-detected',
                        'code': '\n'.join(current_block)
                    })
                in_code = False
                current_block = []
        
        # Handle last block
        if in_code and len(current_block) > 2:
            code_blocks.append({
                'language': 'auto-detected',
                'code': '\n'.join(current_block)
            })
        
        return code_blocks
    
    def _create_final_dataset(self) -> Dict:
        """Create the final training dataset from all synthetic data."""
        return self.dspy_generator.create_training_dataset(self.results['synthetic_data'])
    
    def _save_pipeline_results(self):
        """Save all pipeline results to files."""
        timestamp = int(time.time())
        
        # Save raw results
        results_file = self.output_dir / f"pipeline_results_{timestamp}.json"
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"📁 Pipeline results saved to: {results_file}")
        
        # Save final dataset
        if self.results['synthetic_data']:
            final_dataset = self._create_final_dataset()
            dataset_file = self.output_dir / f"canton_training_dataset_{timestamp}.json"
            
            with open(dataset_file, 'w', encoding='utf-8') as f:
                json.dump(final_dataset, f, indent=2, ensure_ascii=False)
            
            print(f"📚 Training dataset saved to: {dataset_file}")
            return dataset_file
        
        return None
    
    def get_pipeline_stats(self) -> Dict:
        """Get statistics about the pipeline results."""
        stats = {
            'web_sources_scraped': len(self.results['web_scraping']),
            'pdfs_processed': len(self.results['pdf_processing']),
            'synthetic_sources': len(self.results['synthetic_data']),
            'total_errors': len(self.results['errors']),
            'total_training_examples': sum(
                item.get('total_examples', 0) 
                for item in self.results['synthetic_data']
            )
        }
        
        return stats

# Convenience function for running the pipeline
def run_canton_ingestion(config_path: str = "./ingestion/config/sources.yaml", max_workers: int = 3) -> Dict:
    """Run the complete Canton ingestion pipeline."""
    pipeline = CantonIngestionPipeline(config_path)
    return pipeline.run_full_pipeline(max_workers=max_workers)