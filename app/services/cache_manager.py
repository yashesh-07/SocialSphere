import redis
import json
from typing import List, Dict, Any, Optional
from app.config.settings import settings

class CacheManager:
    def __init__(self):
        self.client = redis.Redis.from_url(settings.redis_url, decode_responses=True)

    def push_to_timeline_cache(self, user_id: int, post_id: int, timestamp: float) -> None:
        """Appends a post ID into a specific user's personal timeline cache."""
        feed_key = f"user:{user_id}:feed"
        pipeline = self.client.pipeline()
        pipeline.zadd(feed_key, {str(post_id): timestamp})
        pipeline.zremrangebyrank(feed_key, 0, -1001)  # Trim to keep only the latest 1,000 items
        pipeline.execute()

    def get_timeline_cache(self, user_id: int, limit: int, offset: int) -> List[int]:
        """Fetches a paginated slide of post IDs from the user's cached timeline."""
        feed_key = f"user:{user_id}:feed"
        start = offset
        stop = offset + limit - 1
        return [int(pid) for pid in self.client.zrevrange(feed_key, start, stop)]

    def set_post_hydration_cache(self, post_id: int, post_data: dict, ttl: int = 86400) -> None:
        """Caches raw post string metadata inside hot memory."""
        key = f"post:{post_id}:data"
        self.client.setex(key, ttl, json.dumps(post_data))

    def get_post_hydration_cache(self, post_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves raw content fields for a specific post id out of hot memory."""
        key = f"post:{post_id}:data"
        data = self.client.get(key)
        return json.loads(data) if data else None

    # 🌟 CELEBRITY CORE EXTENSIONS
    def push_to_celebrity_cache(self, celebrity_id: int, post_id: int, timestamp: float) -> None:
        """Pushes a high-profile post pointer into a shared celebrity global timeline."""
        celeb_key = f"celebrity:{celebrity_id}:feed"
        pipeline = self.client.pipeline()
        pipeline.zadd(celeb_key, {str(post_id): timestamp})
        pipeline.zremrangebyrank(celeb_key, 0, -501)  # Keep the latest 500 updates globally
        pipeline.execute()

    def get_celebrity_cache(self, celebrity_id: int, limit: int) -> List[int]:
        """Reads latest posts directly out of a celebrity's shared stream key."""
        celeb_key = f"celebrity:{celebrity_id}:feed"
        return [int(pid) for pid in self.client.zrevrange(celeb_key, 0, limit - 1)]

    def get_last_celebrity_sync_time(self, user_id: int) -> float:
        """Tracks exactly when this distinct user last pulled incremental updates."""
        key = f"user:{user_id}:last_celeb_sync"
        val = self.client.get(key)
        return float(val) if val else 0.0

    def set_last_celebrity_sync_time(self, user_id: int, timestamp: float) -> None:
        """Sets the new cursor tracking checkpoint ceiling."""
        key = f"user:{user_id}:last_celeb_sync"
        self.client.set(key, timestamp)

cache_manager = CacheManager()