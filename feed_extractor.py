#!/usr/bin/env python3
"""
Feed Extractor - Extract latest articles from developer blog RSS feeds.

This script reads RSS feed URLs from blogs.txt, fetches the latest articles,
saves article content to the articles/ folder, and tracks processed articles 
in processed.txt.
"""

import argparse
import feedparser
import os
import re
import requests
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False
    print("⚠️  BeautifulSoup not installed. Run: pip install beautifulsoup4")


BLOGS_FILE = "blogs.txt"
PROCESSED_FILE = "processed.txt"
ARTICLES_DIR = "articles"
COMBINED_FILE = "combined_articles.md"


def sanitize_filename(title: str, max_length: int = 80) -> str:
    """Convert a title to a safe filename."""
    # Remove or replace invalid filename characters
    safe = re.sub(r'[<>:"/\\|?*]', '', title)
    safe = re.sub(r'\s+', '_', safe)
    safe = re.sub(r'[^\w\-_.]', '', safe)
    safe = safe.strip('._')
    
    if len(safe) > max_length:
        safe = safe[:max_length].rstrip('_')
    
    return safe or "untitled"


def fetch_article_content(url: str) -> tuple[str, str]:
    """
    Fetch and extract the main content from an article URL.
    Returns (content, error_message).
    """
    if not HAS_BS4:
        return "", "BeautifulSoup not installed"
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Remove unwanted elements
        for element in soup.find_all(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe', 'noscript']):
            element.decompose()
        
        # Try to find the main article content
        # Different sites use different containers
        content_selectors = [
            'article',
            '[role="main"]',
            '.post-content',
            '.article-content',
            '.entry-content',
            '.blog-post',
            '.post-body',
            'main',
            '#content',
            '.content'
        ]
        
        article_content = None
        for selector in content_selectors:
            article_content = soup.select_one(selector)
            if article_content:
                break
        
        if not article_content:
            # Fallback to body
            article_content = soup.body
        
        if article_content:
            # Extract text while preserving some structure
            lines = []
            for element in article_content.find_all(['h1', 'h2', 'h3', 'h4', 'p', 'li', 'pre', 'code', 'blockquote']):
                text = element.get_text(strip=True)
                if not text:
                    continue
                    
                if element.name == 'h1':
                    lines.append(f"\n# {text}\n")
                elif element.name == 'h2':
                    lines.append(f"\n## {text}\n")
                elif element.name == 'h3':
                    lines.append(f"\n### {text}\n")
                elif element.name == 'h4':
                    lines.append(f"\n#### {text}\n")
                elif element.name == 'li':
                    lines.append(f"- {text}")
                elif element.name in ['pre', 'code']:
                    lines.append(f"\n```\n{text}\n```\n")
                elif element.name == 'blockquote':
                    lines.append(f"\n> {text}\n")
                else:
                    lines.append(text)
            
            content = '\n'.join(lines)
            return content, ""
        
        return "", "Could not find article content"
        
    except requests.Timeout:
        return "", "Request timed out"
    except requests.RequestException as e:
        return "", f"Request failed: {e}"
    except Exception as e:
        return "", f"Error parsing content: {e}"


def save_article_content(article: dict, content: str) -> str:
    """Save article content to a markdown file. Returns the filepath."""
    # Create articles directory if needed
    os.makedirs(ARTICLES_DIR, exist_ok=True)
    
    # Create filename from date and title
    date_prefix = article['date'].replace('-', '')
    safe_title = sanitize_filename(article['title'])
    filename = f"{date_prefix}_{safe_title}.md"
    filepath = os.path.join(ARTICLES_DIR, filename)
    
    # Build markdown content
    md_content = f"""# {article['title']}

**Source:** {article['feed']}  
**Date:** {article['date']}  
**URL:** {article['url']}

---

{content}
"""
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(md_content)
    
    return filepath


def create_combined_file():
    """Combine all article files into a single markdown file."""
    if not os.path.exists(ARTICLES_DIR):
        return None
    
    # Get all markdown files
    article_files = sorted(
        [f for f in os.listdir(ARTICLES_DIR) if f.endswith('.md')],
        reverse=True  # Newest first (files start with date)
    )
    
    if not article_files:
        return None
    
    combined_content = f"""# Combined AI Articles Feed

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  
**Total Articles:** {len(article_files)}

---

## Table of Contents

"""
    
    # Build table of contents
    for i, filename in enumerate(article_files, 1):
        # Extract date and title from filename
        name = filename.replace('.md', '')
        if '_' in name:
            date_part = name[:8]
            title_part = name[9:].replace('_', ' ')
            date_formatted = f"{date_part[:4]}-{date_part[4:6]}-{date_part[6:8]}"
            combined_content += f"{i}. [{title_part[:60]}{'...' if len(title_part) > 60 else ''}](#{i}-{name[:40]}) ({date_formatted})\n"
        else:
            combined_content += f"{i}. [{name}](#{i}-{name[:40]})\n"
    
    combined_content += "\n---\n\n"
    
    # Add each article
    for i, filename in enumerate(article_files, 1):
        filepath = os.path.join(ARTICLES_DIR, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            article_content = f.read()
        
        name = filename.replace('.md', '')
        combined_content += f"<a id=\"{i}-{name[:40]}\"></a>\n\n"
        combined_content += article_content
        combined_content += "\n\n---\n\n"
    
    # Write combined file
    with open(COMBINED_FILE, 'w', encoding='utf-8') as f:
        f.write(combined_content)
    
    return COMBINED_FILE


def load_processed_articles() -> set:
    """Load already processed article URLs from processed.txt."""
    processed = set()
    if os.path.exists(PROCESSED_FILE):
        with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                # Skip empty lines and comments
                if line and not line.startswith("#"):
                    # Extract URL from the line (format: "YYYY-MM-DD | Title | URL")
                    parts = line.split(" | ")
                    if len(parts) >= 3:
                        processed.add(parts[-1])  # URL is the last part
    return processed


def save_article(title: str, url: str, publish_date: str):
    """Append a processed article to processed.txt."""
    with open(PROCESSED_FILE, "a", encoding="utf-8") as f:
        f.write(f"{publish_date} | {title} | {url}\n")


def load_blog_feeds() -> list:
    """Load RSS feed URLs from blogs.txt."""
    feeds = []
    if not os.path.exists(BLOGS_FILE):
        print(f"Error: {BLOGS_FILE} not found!")
        return feeds
    
    with open(BLOGS_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # Skip empty lines and comments
            if line and not line.startswith("#"):
                feeds.append(line)
    
    return feeds


def parse_publish_date(entry) -> str:
    """Extract and format the publish date from a feed entry."""
    # Try different date fields that RSS feeds might use
    date_fields = ['published_parsed', 'updated_parsed', 'created_parsed']
    
    for field in date_fields:
        if hasattr(entry, field) and getattr(entry, field):
            try:
                time_struct = getattr(entry, field)
                dt = datetime(*time_struct[:6])
                return dt.strftime("%Y-%m-%d")
            except (TypeError, ValueError):
                continue
    
    # Fallback to today's date if no date found
    return datetime.now().strftime("%Y-%m-%d")


def extract_articles_from_feed(feed_url: str, processed_urls: set, cutoff_date: datetime = None) -> list:
    """Fetch and parse articles from an RSS feed."""
    new_articles = []
    filtered_count = 0
    
    print(f"\n📡 Fetching: {feed_url}")
    
    try:
        feed = feedparser.parse(feed_url)
        
        if feed.bozo and feed.bozo_exception:
            print(f"  ⚠️  Warning: Feed had parsing issues: {feed.bozo_exception}")
        
        if not feed.entries:
            print("  ❌ No entries found in feed")
            return new_articles
        
        feed_title = feed.feed.get('title', 'Unknown Feed')
        print(f"  📰 Feed: {feed_title}")
        print(f"  📊 Found {len(feed.entries)} entries")
        
        for entry in feed.entries:
            url = entry.get('link', '')
            title = entry.get('title', 'No Title')
            
            if url and url not in processed_urls:
                publish_date = parse_publish_date(entry)
                
                # Apply date filter if specified
                if cutoff_date:
                    try:
                        article_dt = datetime.strptime(publish_date, "%Y-%m-%d")
                        if article_dt < cutoff_date:
                            filtered_count += 1
                            continue
                    except ValueError:
                        pass  # If date parsing fails, include the article
                
                new_articles.append({
                    'title': title,
                    'url': url,
                    'date': publish_date,
                    'feed': feed_title
                })
        
        status = f"  ✨ New articles: {len(new_articles)}"
        if cutoff_date and filtered_count > 0:
            status += f" (filtered out {filtered_count} older)"
        print(status)
        
    except Exception as e:
        print(f"  ❌ Error fetching feed: {e}")
    
    return new_articles


def initialize_processed_file():
    """Create processed.txt with a header if it doesn't exist."""
    if not os.path.exists(PROCESSED_FILE):
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            f.write("# Processed Articles\n")
            f.write("# Format: YYYY-MM-DD | Title | URL\n")
            f.write("#" + "=" * 70 + "\n\n")
        print(f"📝 Created {PROCESSED_FILE}")


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Extract latest articles from developer blog RSS feeds.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python feed_extractor.py              # All new articles (no date filter)
  python feed_extractor.py --today      # Articles from today only
  python feed_extractor.py --week       # Articles from last 7 days
  python feed_extractor.py --days 3     # Articles from last 3 days
"""
    )
    
    time_group = parser.add_mutually_exclusive_group()
    time_group.add_argument(
        '--today', '-t',
        action='store_true',
        help='Only articles published today'
    )
    time_group.add_argument(
        '--week', '-w',
        action='store_true',
        help='Only articles from the last 7 days'
    )
    time_group.add_argument(
        '--days', '-d',
        type=int,
        metavar='N',
        help='Only articles from the last N days'
    )
    
    return parser.parse_args()


def main():
    """Main function to extract articles from all configured blogs."""
    args = parse_args()
    
    # Determine cutoff date based on arguments
    cutoff_date = None
    timeframe_msg = "all time"
    
    if args.today:
        cutoff_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        timeframe_msg = "today"
    elif args.week:
        cutoff_date = datetime.now() - timedelta(days=7)
        cutoff_date = cutoff_date.replace(hour=0, minute=0, second=0, microsecond=0)
        timeframe_msg = "last 7 days"
    elif args.days:
        cutoff_date = datetime.now() - timedelta(days=args.days)
        cutoff_date = cutoff_date.replace(hour=0, minute=0, second=0, microsecond=0)
        timeframe_msg = f"last {args.days} day(s)"
    
    print("=" * 60)
    print("🌅 Morning Feed - Developer Blog Extractor")
    print("=" * 60)
    
    if cutoff_date:
        print(f"\n🕐 Timeframe: {timeframe_msg} (since {cutoff_date.strftime('%Y-%m-%d')})")
    else:
        print(f"\n🕐 Timeframe: {timeframe_msg}")
    
    # Initialize processed file if needed
    initialize_processed_file()
    
    # Load already processed articles
    processed_urls = load_processed_articles()
    print(f"📚 Already processed: {len(processed_urls)} articles")
    
    # Load blog feeds
    feeds = load_blog_feeds()
    if not feeds:
        print("\n❌ No feeds configured in blogs.txt")
        return
    
    print(f"📋 Configured feeds: {len(feeds)}")
    
    # Extract articles from all feeds
    all_new_articles = []
    for feed_url in feeds:
        articles = extract_articles_from_feed(feed_url, processed_urls, cutoff_date)
        all_new_articles.extend(articles)
    
    # Save new articles
    if all_new_articles:
        print(f"\n{'=' * 60}")
        print(f"📥 Processing {len(all_new_articles)} new article(s):")
        print("=" * 60)
        
        for i, article in enumerate(all_new_articles, 1):
            # Clean title for display (remove newlines, limit length)
            clean_title = article['title'].replace('\n', ' ').strip()
            if len(clean_title) > 50:
                clean_title = clean_title[:47] + "..."
            
            print(f"\n  [{i}/{len(all_new_articles)}] 📄 {clean_title}")
            print(f"       📅 {article['date']}")
            
            # Fetch article content
            print(f"       ⏳ Fetching content...", end="", flush=True)
            content, error = fetch_article_content(article['url'])
            
            if content:
                filepath = save_article_content(article, content)
                print(f"\r       ✅ Saved to {filepath}")
            else:
                # Save with just metadata if content fetch failed
                filepath = save_article_content(article, f"*Content could not be extracted: {error}*\n\nPlease visit the original URL to read the article.")
                print(f"\r       ⚠️  Saved (no content): {error}")
            
            # Record in processed.txt
            save_article(article['title'], article['url'], article['date'])
    else:
        print(f"\n{'=' * 60}")
        print("✅ No new articles found - all up to date!")
        print("=" * 60)
    
    # Create combined file
    if os.path.exists(ARTICLES_DIR) and os.listdir(ARTICLES_DIR):
        combined_path = create_combined_file()
        if combined_path:
            print(f"   📚 Combined file: {combined_path}")
    
    print(f"\n✨ Done!")
    print(f"   📋 Processed articles log: {PROCESSED_FILE}")
    print(f"   📁 Article content saved to: {ARTICLES_DIR}/\n")


if __name__ == "__main__":
    main()
