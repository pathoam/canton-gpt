"""Firecrawl client for web scraping with image and text extraction."""

import os
import json
import hashlib
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import requests
from firecrawl import FirecrawlApp
from urllib.parse import urljoin, urlparse
import base64
from PIL import Image
from io import BytesIO

class FirecrawlClient:
    """Enhanced Firecrawl client that extracts text and preserves images with context."""
    
    def __init__(self, api_key: Optional[str] = None, output_dir: str = "./data/raw"):
        self.api_key = api_key or os.getenv("FIRECRAWL_API_KEY")
        if not self.api_key:
            raise ValueError("Firecrawl API key required")
            
        self.app = FirecrawlApp(api_key=self.api_key)
        self.output_dir = Path(output_dir)
        self.web_content_dir = self.output_dir / "web_content"
        self.images_dir = self.output_dir / "images"
        
        # Create directories
        self.web_content_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)
        
    def scrape_url(self, url: str, options: Dict = None) -> Dict:
        """Scrape a single URL with enhanced image extraction."""
        default_options = {
            'formats': ['markdown', 'html'],
            'onlyMainContent': True,
            'includeTags': ['img', 'figure', 'code', 'pre'],
            'excludeTags': ['nav', 'header', 'footer', 'ads'],
            'waitFor': 3000,
            'screenshot': True
        }
        
        if options:
            default_options.update(options)
            
        try:
            result = self.app.scrape_url(url, default_options)
            
            if result.get('success'):
                return self._process_scraped_content(url, result)
            else:
                print(f"Failed to scrape {url}: {result.get('error', 'Unknown error')}")
                return {'success': False, 'url': url, 'error': result.get('error')}
                
        except Exception as e:
            print(f"Error scraping {url}: {str(e)}")
            return {'success': False, 'url': url, 'error': str(e)}
    
    def _process_scraped_content(self, url: str, result: Dict) -> Dict:
        """Process scraped content and extract images with context."""
        url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
        base_filename = f"{urlparse(url).netloc}_{url_hash}"
        
        processed_data = {
            'url': url,
            'success': True,
            'timestamp': result.get('timestamp'),
            'title': result.get('title', ''),
            'markdown': result.get('markdown', ''),
            'html': result.get('html', ''),
            'images': [],
            'text_blocks': [],
            'metadata': result.get('metadata', {})
        }
        
        # Extract and download images
        if 'html' in result:
            images_data = self._extract_images_from_html(result['html'], url)
            processed_data['images'] = self._download_and_associate_images(
                images_data, base_filename, processed_data['markdown']
            )
        
        # Process text into blocks
        processed_data['text_blocks'] = self._process_text_blocks(
            processed_data['markdown'], processed_data['images']
        )
        
        # Save processed content
        content_file = self.web_content_dir / f"{base_filename}.json"
        with open(content_file, 'w', encoding='utf-8') as f:
            json.dump(processed_data, f, indent=2, ensure_ascii=False)
            
        return processed_data
    
    def _extract_images_from_html(self, html: str, base_url: str) -> List[Dict]:
        """Extract image URLs and alt text from HTML."""
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html, 'html.parser')
        images = []
        
        for img in soup.find_all('img'):
            src = img.get('src')
            if not src:
                continue
                
            # Convert relative URLs to absolute
            if src.startswith('//'):
                src = 'https:' + src
            elif src.startswith('/'):
                src = urljoin(base_url, src)
            elif not src.startswith('http'):
                src = urljoin(base_url, src)
            
            images.append({
                'src': src,
                'alt': img.get('alt', ''),
                'title': img.get('title', ''),
                'width': img.get('width'),
                'height': img.get('height'),
                'context': self._get_image_context(img, soup)
            })
            
        return images
    
    def _get_image_context(self, img_tag, soup, context_chars: int = 500) -> str:
        """Extract surrounding text context for an image."""
        # Get parent elements that might contain descriptive text
        parent = img_tag.parent
        context_text = ""
        
        # Look for figure caption, surrounding paragraphs, etc.
        if parent.name == 'figure':
            caption = parent.find('figcaption')
            if caption:
                context_text += caption.get_text().strip() + " "
        
        # Get surrounding text
        for sibling in img_tag.find_all_previous(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])[:3]:
            context_text = sibling.get_text().strip() + " " + context_text
            
        for sibling in img_tag.find_all_next(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])[:3]:
            context_text += " " + sibling.get_text().strip()
        
        return context_text[:context_chars].strip()
    
    def _download_and_associate_images(self, images_data: List[Dict], base_filename: str, markdown_text: str) -> List[Dict]:
        """Download images and create associations with text."""
        downloaded_images = []
        
        for i, img_data in enumerate(images_data):
            try:
                response = requests.get(img_data['src'], timeout=10)
                response.raise_for_status()
                
                # Determine file extension
                content_type = response.headers.get('content-type', '')
                if 'png' in content_type:
                    ext = 'png'
                elif 'jpeg' in content_type or 'jpg' in content_type:
                    ext = 'jpg'
                elif 'svg' in content_type:
                    ext = 'svg'
                elif 'gif' in content_type:
                    ext = 'gif'
                else:
                    ext = 'png'  # default
                
                # Save image
                img_filename = f"{base_filename}_img_{i:03d}.{ext}"
                img_path = self.images_dir / img_filename
                
                with open(img_path, 'wb') as f:
                    f.write(response.content)
                
                # Create image metadata
                img_metadata = {
                    'filename': img_filename,
                    'path': str(img_path),
                    'original_url': img_data['src'],
                    'alt_text': img_data['alt'],
                    'title': img_data['title'],
                    'context': img_data['context'],
                    'file_size': len(response.content),
                    'dimensions': self._get_image_dimensions(response.content)
                }
                
                downloaded_images.append(img_metadata)
                
            except Exception as e:
                print(f"Failed to download image {img_data['src']}: {str(e)}")
                continue
                
        return downloaded_images
    
    def _get_image_dimensions(self, image_data: bytes) -> Tuple[Optional[int], Optional[int]]:
        """Get image dimensions from binary data."""
        try:
            with Image.open(BytesIO(image_data)) as img:
                return img.size
        except Exception:
            return None, None
    
    def _process_text_blocks(self, markdown: str, images: List[Dict]) -> List[Dict]:
        """Process markdown into text blocks with image associations."""
        blocks = []
        current_block = ""
        lines = markdown.split('\n')
        
        for i, line in enumerate(lines):
            if line.strip():
                current_block += line + "\n"
            else:
                # End of block
                if current_block.strip():
                    block_data = {
                        'text': current_block.strip(),
                        'type': self._classify_text_block(current_block),
                        'line_start': i - current_block.count('\n'),
                        'line_end': i,
                        'associated_images': self._find_associated_images(current_block, images)
                    }
                    blocks.append(block_data)
                current_block = ""
        
        # Handle last block
        if current_block.strip():
            block_data = {
                'text': current_block.strip(),
                'type': self._classify_text_block(current_block),
                'line_start': len(lines) - current_block.count('\n'),
                'line_end': len(lines),
                'associated_images': self._find_associated_images(current_block, images)
            }
            blocks.append(block_data)
            
        return blocks
    
    def _classify_text_block(self, text: str) -> str:
        """Classify the type of text block."""
        text = text.strip()
        
        if text.startswith('#'):
            return 'header'
        elif text.startswith('```'):
            return 'code'
        elif text.startswith('- ') or text.startswith('* '):
            return 'list'
        elif text.startswith('>'):
            return 'quote'
        elif len(text.split()) < 10:
            return 'short'
        else:
            return 'paragraph'
    
    def _find_associated_images(self, text_block: str, images: List[Dict]) -> List[str]:
        """Find images that are contextually related to a text block."""
        associated = []
        text_lower = text_block.lower()
        
        for img in images:
            # Check if image context overlaps with text block
            if img['context']:
                context_lower = img['context'].lower()
                # Simple keyword matching - could be enhanced with semantic similarity
                common_words = set(text_lower.split()) & set(context_lower.split())
                if len(common_words) >= 3:  # Threshold for association
                    associated.append(img['filename'])
                    
            # Also check alt text and title
            if img['alt_text'] and any(word in text_lower for word in img['alt_text'].lower().split()):
                associated.append(img['filename'])
                
        return list(set(associated))  # Remove duplicates

    def crawl_multiple_urls(self, urls: List[str], max_concurrent: int = 3) -> List[Dict]:
        """Crawl multiple URLs with rate limiting."""
        results = []
        
        for url in urls:
            print(f"Scraping: {url}")
            result = self.scrape_url(url)
            results.append(result)
            
        return results