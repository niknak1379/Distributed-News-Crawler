#!/usr/bin/env python3
"""
Seed the crawl queue with initial URLs
Run this from your local machine or Instance 1
"""

import redis
import sys

def seed_queue(redis_host, start_urls):
    """Add URLs to the crawl queue"""
    r = redis.Redis(
        host=redis_host,
        port=6379,
        db=0,
        decode_responses=True
    )
    
    for url in start_urls:
        r.lpush('news_crawler:start_urls', url)
        print(f"Added: {url}")
    
    print(f"\nTotal URLs in queue: {r.llen('news_crawler:start_urls')}")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python seed_queue.py <redis_host>")
        print("Example: python seed_queue.py 10.0.1.100")
        sys.exit(1)
    
    redis_host = sys.argv[1]
    
    # Add your start URLs here
    start_urls = [
        'https://theintercept.com/',
    ]
    
    seed_queue(redis_host, start_urls)
