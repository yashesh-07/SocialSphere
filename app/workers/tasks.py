from app.workers.celery_app import celery_instance
from app.database.session import SessionLocal
from app.services.graph_service import GraphService
from app.services.cache_manager import cache_manager
from app.config.settings import settings

@celery_instance.task(name="app.workers.tasks.dispatch_post_fanout")
def dispatch_post_fanout(user_id: int, post_id: int, timestamp: float) -> str:
    db = SessionLocal()
    try:
        friend_count = GraphService.get_follower_count(db, user_id)
        
        # 🌟 Hybrid Path Evaluation
        if friend_count >= settings.CELEBRITY_THRESHOLD:
            # Drop into unified global stream. Do NOT run heavy fanout loops across millions of caches.
            cache_manager.push_to_celebrity_cache(celebrity_id=user_id, post_id=post_id, timestamp=timestamp)
            return f"Celebrity scale handled. Updated shared stream for user {user_id}."
        
        # Regular User Path (Fan-out on Write)
        friend_ids = GraphService.get_friend_ids(db, user_id)
        for friend_id in friend_ids:
            cache_manager.push_to_timeline_cache(user_id=friend_id, post_id=post_id, timestamp=timestamp)
            
        return f"Fanout processed. Injected into {len(friend_ids)} active friend timelines."
    finally:
        db.close()