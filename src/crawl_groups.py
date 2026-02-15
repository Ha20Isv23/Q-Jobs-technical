import argparse
import json
import logging
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse
import hashlib

from bs4 import BeautifulSoup
from tqdm import tqdm

from src.utils import setup_logging, get_session, slugify
from src.parse_group import parse_group_html
from src.enrich_lab_site import discover_links, classify_url, extract_clean_text

# Constants
BASE_URL = "https://www.quantiki.org"
START_URL = "https://www.quantiki.org/groups"
DATA_DIR = Path("data")
RAW_HTML_DIR = DATA_DIR / "raw_html"
PARSED_DIR = DATA_DIR / "parsed"
LOGS_DIR = DATA_DIR / "logs"

def parse_listing_page(html_content):
    """
    Extracts group URLs and the next page URL from a listing page.
    """
    soup = BeautifulSoup(html_content, 'lxml')
    
    # Extract Group URLs
    group_links = []
    # Select all rows in the table
    rows = soup.select('table.views-table tbody tr')
    for row in rows:
        link_tag = row.select_one('td.views-field-title a')
        if link_tag and link_tag.get('href'):
            href = link_tag.get('href')
            full_url = urljoin(BASE_URL, href)
            group_links.append(full_url)
            
    # Extract Next Page URL
    next_page_url = None
    next_link = soup.select_one('li.pager-next a')
    if next_link and next_link.get('href'):
        next_page_url = urljoin(BASE_URL, next_link.get('href'))
        
    return group_links, next_page_url

def enrich_group_data(group_data, session, args):
    """
    Crawls the lab website and adds enrichment data.
    """
    lab_url = group_data.get('webpage_url')
    if not lab_url:
        return group_data

    logging.info(f"Enriching group: {group_data.get('name')} - {lab_url}")
    
    enrichment = {
        "lab_pages": [],
        "lab_card_text": ""
    }
    
    pages_to_crawl = [lab_url]
    crawled_pages = set()
    pages_data = []

    # BFS Crawl of Lab Site
    while pages_to_crawl and len(crawled_pages) < args.max_pages_per_site:
        current_url = pages_to_crawl.pop(0)
        
        if current_url in crawled_pages:
            continue
        crawled_pages.add(current_url)
        
        # Save hash for filename
        url_hash = hashlib.md5(current_url.encode('utf-8')).hexdigest()
        lab_file_path = RAW_HTML_DIR / f"lab_{url_hash}.html"
        
        html_content = ""
        if lab_file_path.exists() and not args.refresh:
             # logging.debug(f"Loading cached lab page: {current_url}")
             try:
                 html_content = lab_file_path.read_text(encoding='utf-8')
             except Exception as e:
                 logging.warning(f"Failed to read cached lab page {current_url}: {e}")
        else:
            try:
                # logging.debug(f"Fetching lab page: {current_url}")
                resp = session.get(current_url, timeout=15)
                resp.raise_for_status()
                
                # Basic content type check
                ct = resp.headers.get('Content-Type', '').lower()
                if 'text/html' not in ct:
                    logging.debug(f"Skipping non-HTML: {current_url} ({ct})")
                    continue
                    
                html_content = resp.text
                lab_file_path.write_text(html_content, encoding='utf-8')
                time.sleep(args.rate_limit)
            except Exception as e:
                logging.warning(f"Failed to fetch lab page {current_url}: {e}")
                continue

        if not html_content:
            continue

        # Extract Info
        clean_text = extract_clean_text(html_content)
        page_type = classify_url(current_url, anchor_text="") # Anchor text missing here, improvement possible
        
        # Extract title
        soup = BeautifulSoup(html_content, 'lxml')
        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        
        page_info = {
            "url": current_url,
            "title": title,
            "type": page_type,
            "text_content": clean_text
        }
        pages_data.append(page_info)
        
        # Discover links for next iteration
        if len(crawled_pages) < args.max_pages_per_site:
            new_links = discover_links(html_content, current_url)
            for link in new_links:
                if link not in crawled_pages and link not in pages_to_crawl:
                    pages_to_crawl.append(link)
    
    # Generate Lab Card Text
    # MVP: Concatenate text from relevant pages (Home, Research, About)
    # Priority: Research > About > Home > Others
    card_text_parts = []
    
    # Helper to get text by type
    def get_text_by_type(ptype):
        return [p['text_content'] for p in pages_data if p['type'] == ptype]

    for ptype in ['research', 'about', 'home', 'people', 'other']:
        texts = get_text_by_type(ptype)
        for t in texts:
            if t and t not in card_text_parts: # Simple dedup
                 card_text_parts.append(t)
    
    full_text = "\n\n".join(card_text_parts)
    # Clip to ~6000 chars
    enrichment['lab_card_text'] = full_text[:6000]
    enrichment['lab_pages'] = pages_data
    
    group_data['enrichment'] = enrichment
    return group_data

def main():
    parser = argparse.ArgumentParser(description="Crawl Quantiki Research Groups")
    parser.add_argument("--out", default=str(PARSED_DIR / "groups.jsonl"), help="Output JSONL file")
    parser.add_argument("--max-pages", type=int, default=None, help="Maximum number of listing pages to crawl")
    parser.add_argument("--refresh", action="store_true", help="Refetch existing HTML files")
    parser.add_argument("--rate-limit", type=float, default=1.0, help="Seconds to wait between requests")
    
    # Enrichment flags
    parser.add_argument("--enrich-labs", action="store_true", help="Enable crawling of lab websites")
    parser.add_argument("--max-sites", type=int, default=None, help="Max number of lab sites to crawl (for testing)")
    parser.add_argument("--max-pages-per-site", type=int, default=6, help="Max pages to crawl per lab site")

    args = parser.parse_args()

    # Setup directories
    RAW_HTML_DIR.mkdir(parents=True, exist_ok=True)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    setup_logging(LOGS_DIR)
    
    logging.info(f"Starting crawl. Output: {args.out}")
    
    session = get_session()
    headers = {'User-Agent': 'QuantikiParser/0.1 (Research Project)'}
    
    next_url = START_URL
    page_num = 1
    seen_urls = set()
    total_groups_parsed = 0
    enriched_count = 0
    
    # Open output file
    with open(args.out, 'w', encoding='utf-8') as jsonl_file:
        while next_url:
            if args.max_pages and page_num > args.max_pages:
                logging.info(f"Reached max pages ({args.max_pages}). Stopping.")
                break
                
            logging.info(f"Fetching listing page {page_num}: {next_url}")
            
            # Fetch Listing Page
            listing_file_path = RAW_HTML_DIR / f"groups_list_page_{page_num}.html"
            
            if listing_file_path.exists() and not args.refresh:
                logging.info(f"Loading cached listing page: {listing_file_path}")
                listing_html = listing_file_path.read_text(encoding='utf-8')
            else:
                try:
                    resp = session.get(next_url, headers=headers)
                    resp.raise_for_status()
                    listing_html = resp.text
                    listing_file_path.write_text(listing_html, encoding='utf-8')
                    time.sleep(args.rate_limit)
                except Exception as e:
                    logging.error(f"Failed to fetch listing page {next_url}: {e}")
                    break

            # Parse Listing Page
            group_urls, next_url_candidate = parse_listing_page(listing_html)
            logging.info(f"Found {len(group_urls)} groups on page {page_num}")
            
            # Process Groups
            for group_url in tqdm(group_urls, desc=f"Page {page_num} Groups"):
                if group_url in seen_urls:
                    continue
                seen_urls.add(group_url)
                
                # Slug from URL for filename
                slug = group_url.split("/")[-1]
                if not slug:
                    slug = slugify(group_url)
                
                group_file_path = RAW_HTML_DIR / f"group_{slug}.html"
                
                group_html = None
                if group_file_path.exists() and not args.refresh:
                    group_html = group_file_path.read_text(encoding='utf-8')
                else:
                    try:
                        resp = session.get(group_url, headers=headers)
                        resp.raise_for_status()
                        group_html = resp.text
                        group_file_path.write_text(group_html, encoding='utf-8')
                        time.sleep(args.rate_limit)
                    except Exception as e:
                        logging.error(f"Failed to fetch group {group_url}: {e}")
                        continue
                
                # Parse Group
                if group_html:
                    try:
                        data = parse_group_html(group_html, group_url)
                        
                        # Enrichment
                        if args.enrich_labs:
                            if args.max_sites and enriched_count >= args.max_sites:
                                pass # Skip enrichment if limit reached
                            elif data.get('webpage_url'):
                                try:
                                    data = enrich_group_data(data, session, args)
                                    enriched_count += 1
                                except Exception as e:
                                    logging.error(f"Failed to enrich group {data.get('name')}: {e}")
                        
                        jsonl_file.write(json.dumps(data) + "\n")
                        jsonl_file.flush() # Ensure write
                        total_groups_parsed += 1
                    except Exception as e:
                        logging.error(f"Failed to parse group {group_url}: {e}")

            # Prepare for next page
            if next_url_candidate and next_url_candidate != next_url:
                next_url = next_url_candidate
                page_num += 1
            else:
                logging.info("No next page found. Crawl complete.")
                next_url = None
                
    logging.info(f"Crawl finished. Total groups parsed: {total_groups_parsed}. Enriched: {enriched_count}")

if __name__ == "__main__":
    main()
