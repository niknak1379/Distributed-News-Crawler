"""
News Article Spider for Distributed Crawling
Crawls news sites like The Intercept and extracts article content
Optimized for The Intercept's HTML structure
"""

import scrapy
from scrapy.linkextractors import LinkExtractor
from scrapy.spiders import CrawlSpider, Rule
from datetime import datetime
import hashlib
from urllib.parse import urljoin, urlparse
import re


class NewsArticleSpider(CrawlSpider):
    name = 'news_crawler'
    
    # Configure for The Intercept (can be modified for other sites)
    allowed_domains = ['theintercept.com']
    start_urls = ['https://theintercept.com/']
    
    # Crawl settings
    custom_settings = {
        'CONCURRENT_REQUESTS': 16,
        'DOWNLOAD_DELAY': 1,
        'CONCURRENT_REQUESTS_PER_DOMAIN': 8,
        'ROBOTSTXT_OBEY': True,
        'USER_AGENT': 'NewsBot/1.0 (+http://yoursite.com/bot)',
        
        'AUTOTHROTTLE_ENABLED': True,
        'AUTOTHROTTLE_START_DELAY': 1,
        'AUTOTHROTTLE_MAX_DELAY': 10,
        'AUTOTHROTTLE_TARGET_CONCURRENCY': 2.0,
        
        'ITEM_PIPELINES': {
            'news_crawler.pipelines.DuplicatesPipeline': 100,
            'news_crawler.pipelines.DatabasePipeline': 300,
        },
        
        'HTTPCACHE_ENABLED': True,
        'HTTPCACHE_EXPIRATION_SECS': 86400,
        'HTTPCACHE_DIR': 'httpcache',
    }
    
    # Rules for following links - Optimized for The Intercept
    rules = (
        # Follow article links - The Intercept specific patterns
        Rule(
            LinkExtractor(
                allow=(
                    r'/\d{4}/\d{2}/\d{2}/',  # Date-based URLs: /2025/10/27/
                    r'/article/',
                ),
                deny=(
                    r'/author/', 
                    r'/staff/',  # The Intercept author pages
                    r'/tag/', 
                    r'/category/',
                    r'/collections/', 
                    r'/about', 
                    r'/contact', 
                    r'/privacy',
                    r'/terms',
                    r'/donate',
                    r'/newsletter',
                    r'/podcasts',
                    r'/feeds',
                    r'/search',
                    r'\.(pdf|jpg|png|gif|mp4|zip)$',
                ),
                # Restrict to specific domains if needed
                restrict_css=(
                    'article',  # Article content area
                    '.content-card',  # Related/latest posts
                    '.wide-story-card',  # Story cards
                    '.related-posts',  # Related posts section
                    '.latest-posts',  # Latest posts section
                    'main',  # Main content area
                ),
            ),
            callback='parse_article',
            follow=True
        ),
        
        # Follow pagination and listing pages but don't parse them
        Rule(
            LinkExtractor(
                allow=(r'/page/\d+', r'/politics/', r'/justice/', r'/technology/'),
                deny=(r'/author/', r'/staff/'),
            ),
            follow=True
        ),
    )
    
    def parse_article(self, response):
        """Parse article page and extract structured data"""
        
        if not self.is_article_page(response):
            return
        
        article = {
            'url': response.url,
            'url_hash': hashlib.md5(response.url.encode()).hexdigest(),
            'title': self.extract_title(response),
            'author': self.extract_author(response),
            'crawled_at': datetime.utcnow().isoformat(),
        }
        
        yield article
    
    def is_article_page(self, response):
        """Determine if page is an actual article - optimized for The Intercept"""
        # Check for The Intercept specific article indicators
        has_article_tag = response.css('article.post').get() is not None
        has_article_header = response.css('.article-header').get() is not None
        has_byline = response.css('.article-byline').get() is not None
        has_entry_content = response.css('.entry-content').get() is not None
        
        # Check URL pattern (The Intercept uses /YYYY/MM/DD/slug/)
        url_is_article = bool(re.search(r'/\d{4}/\d{2}/\d{2}/', response.url))
        
        # Avoid listing pages, category pages, and author pages
        is_listing = any([
            'category' in response.url,
            'page=' in response.url,
            '/author/' in response.url,
            '/staff/' in response.url,
            '/tag/' in response.url,
            '/collections/' in response.url,
        ])
        
        return (has_article_tag or has_article_header or has_byline or 
                (has_entry_content and url_is_article)) and not is_listing
    
    def extract_title(self, response):
        """Extract article title with fallbacks"""
        title = (
            response.css('h1.post__title::text').get() or
            response.css('h1.entry-title::text').get() or
            response.css('h1.article-title::text').get() or
            response.css('h1::text').get() or
            response.css('meta[property="og:title"]::attr(content)').get() or
            response.css('title::text').get()
        )
        return title.strip() if title else None
    
    def extract_author(self, response):
        """Extract article author - optimized for The Intercept"""
        # The Intercept specific selectors
        author = (
            response.css('.article-byline__authors a::text').get() or
            response.css('a[rel="author"]::text').get() or
            response.css('.author-name::text').get() or
            response.css('span[itemprop="author"]::text').get() or
            response.css('meta[name="author"]::attr(content)').get()
        )
        return author.strip() if author else None
