# Quantiki Research Groups Parser

A crawler and parser for Quantiki Research Groups pages.

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the crawler:
```bash
python -m src.crawl_groups --out data/parsed/groups.jsonl
```

Options:
- `--max-pages N`: Limit the number of pages to crawl.
- `--refresh`: Force re-download of existing HTML files.
- `--rate-limit N`: Seconds to wait between requests (default: 1.0).

## Output

- Raw HTML: `data/raw_html/`
- Parsed JSONL: `data/parsed/groups.jsonl`
- Logs: `data/logs/`

## Testing

Run tests:
```bash
pytest tests/
```
