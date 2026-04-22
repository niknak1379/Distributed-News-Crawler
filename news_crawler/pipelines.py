"""
Scrapy Pipelines for processing crawled articles
"""

import psycopg2
from psycopg2 import pool
import redis
import os


class DuplicatesPipeline:
    """Filter out duplicate articles using Redis"""
    
    def __init__(self):
        self.redis_client = None
    
    def open_spider(self, spider):
        """Initialize Redis connection"""
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        redis_port = int(os.getenv('REDIS_PORT', 6379))
        redis_password = os.getenv('REDIS_PASSWORD', None)
        
        self.redis_client = redis.Redis(
            host=redis_host,
            port=redis_port,
            password=redis_password,
            db=0,
            decode_responses=True
        )
        spider.logger.info("DuplicatesPipeline: Connected to Redis")
    
    def close_spider(self, spider):
        if self.redis_client:
            self.redis_client.close()
    
    def process_item(self, item, spider):
        """Check if article already exists"""
        url_hash = item.get('url_hash')
        
        if self.redis_client.exists(f"url:{url_hash}"):
            spider.logger.info(f"Duplicate URL: {item['url']}")
            raise DropItem(f"Duplicate URL: {item['url']}")
        
        self.redis_client.setex(f"url:{url_hash}", 2592000, 1)
        return item


class DatabasePipeline:
    """Store articles in PostgreSQL database (RDS)"""
    
    def __init__(self):
        self.connection_pool = None
        self.batch = []
        self.batch_size = 50
    
    def open_spider(self, spider):
        """Initialize database connection pool"""
        try:
            db_host = os.getenv('DATABASE_HOST', 'localhost')
            db_name = os.getenv('DATABASE_NAME', 'news_crawler')
            db_user = os.getenv('DATABASE_USER', 'crawler_user')
            db_password = os.getenv('DATABASE_PASSWORD', 'your_password')
            db_port = int(os.getenv('DATABASE_PORT', 5432))
            
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                1, 20,
                host=db_host,
                database=db_name,
                user=db_user,
                password=db_password,
                port=db_port
            )
            spider.logger.info(f"DatabasePipeline: Connected to RDS PostgreSQL at {db_host}")
            self.create_table_if_not_exists()
        except Exception as e:
            spider.logger.error(f"Database connection failed: {e}")
            raise
    
    def close_spider(self, spider):
        if self.batch:
            self.flush_batch(spider)
        if self.connection_pool:
            self.connection_pool.closeall()
    
    def create_table_if_not_exists(self):
        """Create articles table if it doesn't exist"""
        conn = self.connection_pool.getconn()
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS articles (
                        id SERIAL PRIMARY KEY,
                        url TEXT UNIQUE NOT NULL,
                        url_hash TEXT UNIQUE NOT NULL,
                        title TEXT,
                        author TEXT,
                        crawled_at TIMESTAMP NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                    
                    CREATE INDEX IF NOT EXISTS idx_author 
                        ON articles(author);
                    CREATE INDEX IF NOT EXISTS idx_crawled_at 
                        ON articles(crawled_at DESC);
                    CREATE INDEX IF NOT EXISTS idx_title 
                        ON articles(title);
                """)
                conn.commit()
        finally:
            self.connection_pool.putconn(conn)
    
    def process_item(self, item, spider):
        """Add item to batch for bulk insert"""
        self.batch.append(item)
        if len(self.batch) >= self.batch_size:
            self.flush_batch(spider)
        return item
    
    def flush_batch(self, spider):
        """Insert batch of articles into database"""
        if not self.batch:
            return
        
        conn = self.connection_pool.getconn()
        try:
            with conn.cursor() as cursor:
                insert_query = """
                    INSERT INTO articles (
                        url, url_hash, title, author, crawled_at
                    ) VALUES (
                        %(url)s, %(url_hash)s, %(title)s, %(author)s, %(crawled_at)s
                    )
                    ON CONFLICT (url) DO UPDATE SET
                        title = EXCLUDED.title,
                        author = EXCLUDED.author,
                        updated_at = CURRENT_TIMESTAMP
                """
                cursor.executemany(insert_query, self.batch)
                conn.commit()
                spider.logger.info(f"Inserted {len(self.batch)} articles")
        except Exception as e:
            conn.rollback()
            spider.logger.error(f"Database insert failed: {e}")
            raise
        finally:
            self.connection_pool.putconn(conn)
            self.batch = []


class DropItem(Exception):
    pass
