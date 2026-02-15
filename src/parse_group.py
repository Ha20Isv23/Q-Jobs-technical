from bs4 import BeautifulSoup
from datetime import datetime
from .utils import clean_text

def parse_group_html(html_content, url):
    """
    Parses a Quantiki group detail page.
    Returns a dictionary with structured data.
    """
    soup = BeautifulSoup(html_content, 'lxml')
    data = {
        "source": "quantiki",
        "quantiki_url": url,
        "name": "",
        "short_name": "",
        "research_type": "unknown",
        "webpage_url": "",
        "description": "",
        "tags_raw": [],
        "extracted_contacts": [],
        "parsed_at": datetime.utcnow().isoformat(),
        "parser_version": "0.1.0",
        "source_license_note": "Quantiki content license appears to be GFDL unless stated otherwise; store attribution and source URL."
    }

    # 1. Name
    title_tag = soup.select_one('h1.page-title')
    if title_tag:
        data['name'] = clean_text(title_tag.get_text())

    # 2. Short Name
    short_name_tag = soup.select_one('.field-name-field-short-name .field-item')
    if short_name_tag:
        data['short_name'] = clean_text(short_name_tag.get_text())

    # 3. Research Type
    research_type_tag = soup.select_one('.field-name-field-research-type .field-item')
    if research_type_tag:
        rt_text = clean_text(research_type_tag.get_text()).lower()
        if 'theory' in rt_text and 'experiment' in rt_text:
            data['research_type'] = 'both'
        elif 'theory' in rt_text:
            data['research_type'] = 'theory'
        elif 'experiment' in rt_text:
            data['research_type'] = 'experiment'
        else:
            data['research_type'] = 'unknown'

    # 4. Web Page
    web_page_tag = soup.select_one('.field-name-field-web-page .field-item a')
    if web_page_tag:
        data['webpage_url'] = web_page_tag.get('href', '').strip()

    # 5. Description
    body_tag = soup.select_one('.field-name-body .field-item')
    if body_tag:
        # Preserve paragraphs but clean whitespace
        paragraphs = [clean_text(p.get_text()) for p in body_tag.find_all('p')]
        # If no p tags, try direct text or other structures? 
        # Sample shows <p> tags inside .field-item
        if not paragraphs:
             # Fallback: just get all text
             data['description'] = clean_text(body_tag.get_text())
        else:
             data['description'] = "\n\n".join(paragraphs)

    return data
