import pytest
from pathlib import Path
from src.parse_group import parse_group_html

FIXTURE_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture
def sample_group_html():
    path = Path("data/raw_html/sample_group.html")
    if not path.exists():
        pytest.skip("Sample group HTML not found")
    return path.read_text(encoding='utf-8')

def test_parse_sample_group(sample_group_html):
    url = "https://www.quantiki.org/research-group/quantum-optics-and-quantum-information-group-univ-fed-fluminense-nit%C3%A9roi-rj-brazil"
    data = parse_group_html(sample_group_html, url)
    
    assert data['name'] == "Quantum Optics and Quantum information Group - Univ. Fed. Fluminense, Nitéroi, RJ, Brazil"
    assert data['short_name'] == "Infoptics"
    assert data['research_type'] == "both"
    assert data['webpage_url'] == "http://infoptics.if.uff.br/doku.php?id=startpage"
    assert "Antonio Zelaquett Khoury" in data['description']
    assert data['quantiki_url'] == url
    assert data['source'] == "quantiki"
