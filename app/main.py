from fastapi import FastAPI, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
import time

from app.config.settings import settings
from app.database.session import engine, get_db_context
from app.database.models import Base, Post, User
from app.services.cache_manager import cache_manager
from app.services.graph_service import GraphService
from app.workers.tasks import dispatch_post_fanout

# Initialize underlying database tables on runtime startup
Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.PROJECT_NAME, version="2.1.0")


# --- PYDANTIC VALIDATION SCHEMAS ---
class UserRegisterRequest(BaseModel):
    username: str
    email: EmailStr


# --- DUMMY AUTHENTICATION DEPENDENCY ---
def get_current_user_id(auth_token: str = Query(..., description="Simulated Auth Engine Token ID (Pass your registered user_id)")) -> int:
    try:
        return int(auth_token)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature.")


# --- 0. NEW: USER REGISTRATION ENDPOINT ---
@app.post("/v1/users/register", status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db_context)):
    """
    Registers a new user inside SocialSphere.
    Saves profile to PostgreSQL and initializes tracking checkpoints inside Redis.
    """
    # Guard clause: Check if username or email is already taken
    existing_user = db.query(User).filter(
        (User.username == payload.username) | (User.email == payload.email)
    ).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Registration failed. Username or Email already matches an active account."
        )

    # Step 1: Persist the new profile to PostgreSQL storage
    new_user = User(username=payload.username, email=payload.email)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Step 2: Initialize system memory buffers inside Redis
    # Pre-set their celebrity cursor tracker to the current moment so they don't inherit historical backlogs
    cache_manager.set_last_celebrity_sync_time(user_id=new_user.user_id, timestamp=time.time())

    return {
        "status": "Created",
        "message": "User registered successfully across database and cache partitions.",
        "data": {
            "user_id": new_user.user_id,
            "username": new_user.username,
            "email": new_user.email,
            "created_at": str(new_user.created_at),
            "hint": f"Use auth_token={new_user.user_id} to authenticate subsequent API requests!"
        }
    }


# --- 1. POST PUBLICATION (FAN-OUT ON WRITE ENGINE) ---
@app.post("/v1/posts", status_code=status.HTTP_202_ACCEPTED)
def create_post(
    content: str, 
    media_url: str = None, 
    db: Session = Depends(get_db_context),
    current_user_id: int = Depends(get_current_user_id)
):
    new_post = Post(user_id=current_user_id, content=content, media_url=media_url)
    db.add(new_post)
    db.commit()
    db.refresh(new_post)

    post_payload = {
        "post_id": new_post.post_id, "user_id": new_post.user_id,
        "content": new_post.content, "media_url": new_post.media_url,
        "created_at": str(new_post.created_at)
    }
    cache_manager.set_post_hydration_cache(post_id=new_post.post_id, post_data=post_payload)

    current_timestamp = time.time()
    dispatch_post_fanout.delay(user_id=current_user_id, post_id=new_post.post_id, timestamp=current_timestamp)

    return {"status": "Accepted", "post_id": new_post.post_id}


# --- 2. THE INCREMENTAL FEED CONSUMPTION GATEWAY (PULL ON DEMAND) ---
@app.get("/v1/me/feed")
def get_news_feed(
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db_context),
    current_user_id: int = Depends(get_current_user_id)
):
    # PHASE 1: EXECUTE CELEBRITY UPDATE SYNC ONLY ON FRESH REFRESHES (OFFSET 0)
    if offset == 0:
        current_sync_window_open = time.time()
        last_sync_checkpoint = cache_manager.get_last_celebrity_sync_time(current_user_id)
        
        followed_celebrity_ids = cache_manager.client.smembers(f"user:{current_user_id}:celebrities")
        
        if followed_celebrity_ids:
            redis_pipeline = cache_manager.client.pipeline()
            has_new_activity = False
            
            for celeb_id in followed_celebrity_ids:
                celeb_key = f"celebrity:{celeb_id}:feed"
                delta_post_ids = cache_manager.client.zrevrangebyscore(
                    celeb_key, max=current_sync_window_open, min=last_sync_checkpoint
                )
                
                if delta_post_ids:
                    has_new_activity = True
                    for p_id in delta_post_ids:
                        post_score = cache_manager.client.zscore(celeb_key, p_id) or current_sync_window_open
                        user_feed_key = f"user:{current_user_id}:feed"
                        redis_pipeline.zadd(user_feed_key, {str(p_id): post_score})
                        
            if has_new_activity:
                user_feed_key = f"user:{current_user_id}:feed"
                redis_pipeline.zremrangebyrank(user_feed_key, 0, -1001)
                redis_pipeline.execute()
                
        cache_manager.set_last_celebrity_sync_time(current_user_id, current_sync_window_open)

    # PHASE 2: SERVE UNIFIED READ FROM MEMORY
    cached_post_ids = cache_manager.get_timeline_cache(user_id=current_user_id, limit=limit, offset=offset)
    
    final_feed = []
    
    # Cache Boundary Fallback
    if not cached_post_ids and offset >= 1000:
        friend_ids = GraphService.get_friend_ids(db, user_id=current_user_id)
        fallback_posts = db.query(Post).filter(Post.user_id.in_(friend_ids)).order_by(
            Post.created_at.desc()
        ).limit(limit).offset(offset).all()
        
        for p in fallback_posts:
            final_feed.append({
                "post_id": p.post_id, "user_id": p.user_id,
                "content": p.content, "media_url": p.media_url,
                "created_at": str(p.created_at)
            })
        return {"feed_source": "cold_storage_fallback", "count": len(final_feed), "timeline": final_feed}

    # Hydrate objects out of Post Cache
    for post_id in cached_post_ids:
        post_data = cache_manager.get_post_hydration_cache(post_id)
        if post_data:
            final_feed.append(post_data)

    return {
        "feed_source": "cache_synchronized_hybrid_engine",
        "count": len(final_feed),
        "timeline": final_feed
    }