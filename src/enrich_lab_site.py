import logging
import re
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
from .utils import clean_text

# Keywords to prioritize when selecting internal links
PRIORITY_KEYWORDS = [
    "about", "research", "group", "team", "people", "members",
    "publication", "paper", "job", "opening", "vacancy", "position", "contact"
]

def is_same_domain(base_url, target_url):
    """Checks if target_url belongs to the same domain as base_url."""
    base_domain = urlparse(base_url).netloc
    target_domain = urlparse(target_url).netloc
    return base_domain == target_domain

def discover_links(html_content, base_url):
    """
    Parses HTML to find internal links, prioritizing useful sections.
    Returns a list of unique, full URLs.
    """
    soup = BeautifulSoup(html_content, 'lxml')
    links = set()
    priority_links = []
    other_links = []

    for a_tag in soup.find_all('a', href=True):
        href = a_tag['href'].strip()
        if not href or href.startswith(('javascript:', 'mailto:', 'tel:', '#')):
            continue

        full_url = urljoin(base_url, href)
        
        # Only keep same-domain links
        if not is_same_domain(base_url, full_url):
            continue
            
        # Avoid common non-content types (simple check)
        lower_url = full_url.lower()
        if any(lower_url.endswith(ext) for ext in ['.pdf', '.jpg', '.png', '.zip', '.tar', '.gz']):
            continue

        if full_url in links:
            continue
            
        links.add(full_url)
        
        # Priority check
        anchor_text = a_tag.get_text().lower()
        is_priority = False
        for kw in PRIORITY_KEYWORDS:
            if kw in lower_url or kw in anchor_text:
                is_priority = True
                break
        
        if is_priority:
            priority_links.append(full_url)
        else:
            other_links.append(full_url)
            
    return priority_links + other_links

def classify_url(url, anchor_text=""):
    """
    Classifies a URL into a category based on its path and anchor text.
    Categories: home, research, people, publications, jobs, contact, other
    """
    url_lower = url.lower()
    text_lower = anchor_text.lower()
    
    # Check for Home (often stripped or index)
    path = urlparse(url).path
    if path in ['', '/', '/index.html', '/index.php', '/home']:
        return "home"
        
    if any(kw in url_lower or kw in text_lower for kw in ['research', 'project', 'topic']):
        return "research"
    if any(kw in url_lower or kw in text_lower for kw in ['people', 'member', 'team', 'staff', 'group']):
        return "people"
    if any(kw in url_lower or kw in text_lower for kw in ['publication', 'paper', 'article', 'biblio']):
        return "publications"
    if any(kw in url_lower or kw in text_lower for kw in ['job', 'career', 'vacancy', 'opening', 'position', 'phd', 'postdoc']):
        return "jobs"
    if any(kw in url_lower or kw in text_lower for kw in ['contact', 'location', 'visit']):
        return "contact"
    if any(kw in url_lower or kw in text_lower for kw in ['about', 'intro']):
        return "about"
        
    return "other"

def extract_clean_text(html_content):
    """
    Extracts visible text from HTML, removing boilerplate (nav, footer, scripts).
    """
    soup = BeautifulSoup(html_content, 'lxml')
    
    # Remove unwanted tags
    for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'noscript', 'meta', 'link']):
        tag.decompose()
        
    # Also strip common classes/ids for boilerplate if possible (simple heuristic)
    for selector in ['.nav', '.footer', '#nav', '#footer', '.menu', '.sidebar']:
        for tag in soup.select(selector):
            tag.decompose()
            
    text = soup.get_text(separator=' ')
    return clean_text(text)
