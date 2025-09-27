"""PDF extractor using proven open-source libraries."""

import os
import json
import hashlib
from typing import Dict, List, Optional
from pathlib import Path
import subprocess
import tempfile

# Using proven SOTA libraries:
# - unstructured.io for document parsing
# - marker-pdf for markdown conversion 
# - nougat for academic papers
# - pdfplumber for tables

class PDFExtractor:
    """Wrapper around proven PDF processing libraries."""
    
    def __init__(self, output_dir: str = "./data/raw"):
        self.output_dir = Path(output_dir)
        self.pdf_content_dir = self.output_dir / "pdf_content"
        self.images_dir = self.output_dir / "images"
        
        # Create directories
        self.pdf_content_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)
        
        # Check which tools are available
        self.available_tools = self._check_available_tools()
    
    def _check_available_tools(self) -> Dict[str, bool]:
        """Check which PDF processing tools are available."""
        tools = {
            'marker': self._check_command('marker_single'),
            'nougat': self._check_command('nougat'),
            'unstructured': self._check_python_package('unstructured'),
            'pdfplumber': self._check_python_package('pdfplumber'),
            'pymupdf': self._check_python_package('fitz')
        }
        return tools
    
    def _check_command(self, command: str) -> bool:
        """Check if a command is available."""
        try:
            subprocess.run([command, '--help'], capture_output=True, check=False)
            return True
        except FileNotFoundError:
            return False
    
    def _check_python_package(self, package: str) -> bool:
        """Check if a Python package is available."""
        try:
            __import__(package)
            return True
        except ImportError:
            return False
    
    def extract_pdf(self, pdf_path: str, method: str = 'auto') -> Dict:
        """Extract text and images from PDF using best available method."""
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            return {'success': False, 'error': f'PDF not found: {pdf_path}'}
        
        # Choose best method
        if method == 'auto':
            method = self._choose_best_method(pdf_path)
        
        try:
            if method == 'marker' and self.available_tools['marker']:
                return self._extract_with_marker(pdf_path)
            elif method == 'nougat' and self.available_tools['nougat']:
                return self._extract_with_nougat(pdf_path)
            elif method == 'unstructured' and self.available_tools['unstructured']:
                return self._extract_with_unstructured(pdf_path)
            else:
                return self._extract_with_fallback(pdf_path)
                
        except Exception as e:
            return {'success': False, 'error': str(e), 'filename': pdf_path.name}
    
    def _choose_best_method(self, pdf_path: Path) -> str:
        """Choose the best extraction method based on PDF content."""
        # Simple heuristics - could be enhanced
        if 'whitepaper' in pdf_path.name.lower() or 'paper' in pdf_path.name.lower():
            return 'nougat'  # Best for academic papers
        elif self.available_tools['marker']:
            return 'marker'  # General purpose, good quality
        elif self.available_tools['unstructured']:
            return 'unstructured'  # Good for structured documents
        else:
            return 'fallback'
    
    def _extract_with_marker(self, pdf_path: Path) -> Dict:
        """Extract using marker-pdf (converts to markdown)."""
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                output_path = Path(temp_dir) / f"{pdf_path.stem}.md"
                
                # Run marker
                cmd = ['marker_single', str(pdf_path), str(output_path), '--batch_multiplier', '2']
                result = subprocess.run(cmd, capture_output=True, text=True, check=True)
                
                # Read the markdown output
                with open(output_path, 'r', encoding='utf-8') as f:
                    markdown_content = f.read()
                
                return {
                    'success': True,
                    'method': 'marker',
                    'filename': pdf_path.name,
                    'content': markdown_content,
                    'format': 'markdown',
                    'metadata': {'tool': 'marker-pdf', 'version': 'latest'}
                }
                
        except subprocess.CalledProcessError as e:
            return {'success': False, 'error': f'Marker failed: {e.stderr}'}
    
    def _extract_with_nougat(self, pdf_path: Path) -> Dict:
        """Extract using nougat (best for academic papers)."""
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                # Run nougat
                cmd = ['nougat', str(pdf_path), '--out', temp_dir, '--markdown']
                result = subprocess.run(cmd, capture_output=True, text=True, check=True)
                
                # Find the output file
                output_files = list(Path(temp_dir).glob('*.mmd'))
                if not output_files:
                    return {'success': False, 'error': 'No output file generated by nougat'}
                
                with open(output_files[0], 'r', encoding='utf-8') as f:
                    content = f.read()
                
                return {
                    'success': True,
                    'method': 'nougat',
                    'filename': pdf_path.name,
                    'content': content,
                    'format': 'markdown',
                    'metadata': {'tool': 'nougat', 'version': 'latest'}
                }
                
        except subprocess.CalledProcessError as e:
            return {'success': False, 'error': f'Nougat failed: {e.stderr}'}
    
    def _extract_with_unstructured(self, pdf_path: Path) -> Dict:
        """Extract using unstructured.io."""
        try:
            from unstructured.partition.pdf import partition_pdf
            from unstructured.staging.base import dict_to_elements
            
            # Partition the PDF
            elements = partition_pdf(
                filename=str(pdf_path),
                extract_images_in_pdf=True,
                infer_table_structure=True,
                chunking_strategy="by_title"
            )
            
            # Convert to structured format
            content_blocks = []
            for element in elements:
                block = {
                    'type': str(element.category),
                    'text': str(element),
                    'metadata': element.metadata.to_dict() if hasattr(element, 'metadata') else {}
                }
                content_blocks.append(block)
            
            return {
                'success': True,
                'method': 'unstructured',
                'filename': pdf_path.name,
                'content_blocks': content_blocks,
                'format': 'structured',
                'metadata': {'tool': 'unstructured.io', 'version': 'latest'}
            }
            
        except Exception as e:
            return {'success': False, 'error': f'Unstructured failed: {str(e)}'}
    
    def _extract_with_fallback(self, pdf_path: Path) -> Dict:
        """Fallback extraction using basic libraries."""
        try:
            # Try pdfplumber first
            if self.available_tools['pdfplumber']:
                import pdfplumber
                
                with pdfplumber.open(pdf_path) as pdf:
                    full_text = ""
                    tables = []
                    
                    for page_num, page in enumerate(pdf.pages):
                        page_text = page.extract_text()
                        if page_text:
                            full_text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
                        
                        # Extract tables
                        page_tables = page.extract_tables()
                        for table in page_tables:
                            tables.append({
                                'page': page_num + 1,
                                'data': table
                            })
                
                return {
                    'success': True,
                    'method': 'pdfplumber',
                    'filename': pdf_path.name,
                    'content': full_text,
                    'tables': tables,
                    'format': 'text',
                    'metadata': {'tool': 'pdfplumber', 'version': 'latest'}
                }
            
            # Final fallback to PyMuPDF
            elif self.available_tools['pymupdf']:
                import fitz
                
                doc = fitz.open(pdf_path)
                full_text = ""
                
                for page_num in range(len(doc)):
                    page = doc[page_num]
                    page_text = page.get_text()
                    full_text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
                
                doc.close()
                
                return {
                    'success': True,
                    'method': 'pymupdf',
                    'filename': pdf_path.name,
                    'content': full_text,
                    'format': 'text',
                    'metadata': {'tool': 'PyMuPDF', 'version': 'latest'}
                }
            
            else:
                return {
                    'success': False, 
                    'error': 'No PDF processing tools available. Install marker-pdf, nougat, unstructured, pdfplumber, or PyMuPDF'
                }
                
        except Exception as e:
            return {'success': False, 'error': f'Fallback extraction failed: {str(e)}'}
    
    def process_multiple_pdfs(self, pdf_paths: List[str]) -> List[Dict]:
        """Process multiple PDFs using the best available method for each."""
        results = []
        
        print(f"Available PDF tools: {[k for k, v in self.available_tools.items() if v]}")
        
        for pdf_path in pdf_paths:
            print(f"Processing PDF: {pdf_path}")
            result = self.extract_pdf(pdf_path)
            results.append(result)
            
            # Save individual results
            if result.get('success'):
                pdf_hash = hashlib.md5(Path(pdf_path).name.encode()).hexdigest()[:8]
                result_file = self.pdf_content_dir / f"{Path(pdf_path).stem}_{pdf_hash}.json"
                with open(result_file, 'w', encoding='utf-8') as f:
                    json.dump(result, f, indent=2, ensure_ascii=False)
            
        return results

    def install_dependencies(self):
        """Helper to show installation commands for PDF tools."""
        install_commands = {
            'marker-pdf': 'pip install marker-pdf',
            'nougat': 'pip install nougat-ocr',
            'unstructured': 'pip install "unstructured[pdf]"',
            'pdfplumber': 'pip install pdfplumber',
            'pymupdf': 'pip install PyMuPDF'
        }
        
        print("To install PDF processing tools:")
        for tool, cmd in install_commands.items():
            status = "✓" if self.available_tools.get(tool.replace('-', ''), False) else "✗"
            print(f"{status} {tool}: {cmd}")