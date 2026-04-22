#!/usr/bin/env python3
"""
Monitor crawler progress
"""

import redis
import psycopg2
import sys
from datetime import datetime

def monitor(redis_host, db_host, db_user, db_password):
    """Display crawler statistics"""
    
    # Connect to Redis
    r = redis.Redis(host=redis_host, port=6379, db=0, decode_responses=True)
    
    # Connect to RDS PostgreSQL
    conn = psycopg2.connect(
        host=db_host,
        database='news_crawler',
        user=db_user,
        password=db_password
    )
    
    print("\n=== Crawler Statistics ===")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Database: {db_host}\n")
    
    # Queue stats
    queue_size = r.llen('news_crawler:requests')
    print(f"Pending URLs in queue: {queue_size}")
    
    # Database stats
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM articles")
        total_articles = cur.fetchone()[0]
        print(f"Total articles crawled: {total_articles}")
        
        cur.execute("""
            SELECT COUNT(*) FROM articles 
            WHERE crawled_at > NOW() - INTERVAL '1 hour'
        """)
        recent = cur.fetchone()[0]
        print(f"Articles in last hour: {recent}")
        
        cur.execute("""
            SELECT author, COUNT(*) as count 
            FROM articles 
            WHERE author IS NOT NULL 
            GROUP BY author 
            ORDER BY count DESC 
            LIMIT 5
        """)
        print("\nTop 5 Authors:")
        for author, count in cur.fetchall():
            print(f"  {author}: {count} articles")
    
    conn.close()
    print()

if __name__ == '__main__':
    if len(sys.argv) < 5:
        print("Usage: python monitor.py <redis_host> <rds_host> <db_user> <db_password>")
        print("Example: python monitor.py 10.0.1.100 news-crawler.xxx.rds.amazonaws.com crawler_user password")
        sys.exit(1)
    
    monitor(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
