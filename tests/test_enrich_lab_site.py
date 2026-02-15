import pytest
from src.enrich_lab_site import discover_links, classify_url, extract_clean_text

HTML_SAMPLE = """
<html>
<body>
    <nav><ul><li><a href="/">Home</a></li><li><a href="/about">About Us</a></li></ul></nav>
    <div class="content">
        <h1>Welcome to Quantum Lab</h1>
        <p>We study <a href="/research/entanglement">entanglement</a> and computing.</p>
        <a href="https://external-university.edu">External Link</a>
        <a href="/team">Meet the Team</a>
        <a href="files/paper.pdf">Download Paper</a>
    </div>
    <footer>Copyright 2026</footer>
</body>
</html>
"""

BASE_URL = "https://quantum-lab.org"

def test_discover_links():
    links = discover_links(HTML_SAMPLE, BASE_URL)
    
    # Expected: /about, /research/entanglement, /team
    # / (home) is often handled, but let's see if it's there. 
    # / and /about are in nav.
    
    expected_substrings = [
        "https://quantum-lab.org/about",
        "https://quantum-lab.org/research/entanglement",
        "https://quantum-lab.org/team"
    ]
    
    # Priority sorting might affect order, but all should be present
    link_strings = [str(l) for l in links]
    
    for exp in expected_substrings:
        assert exp in link_strings
        
    # External link should NOT be present
    assert "https://external-university.edu" not in link_strings
    
    # PDF should NOT be present
    assert "paper.pdf" not in str(link_strings)

def test_classify_url():
    assert classify_url("https://lab.org/research") == "research"
    assert classify_url("https://lab.org/publications") == "publications"
    assert classify_url("https://lab.org/team.html") == "people"
    assert classify_url("https://lab.org/contact-us") == "contact"
    assert classify_url("https://lab.org/jobs") == "jobs"
    assert classify_url("https://lab.org/") == "home"

def test_extract_clean_text():
    text = extract_clean_text(HTML_SAMPLE)
    assert "Welcome to Quantum Lab" in text
    assert "We study entanglement" in text
    assert "Home" not in text # Nav removed
    assert "Copyright" not in text # Footer removed
