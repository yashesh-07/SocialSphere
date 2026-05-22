from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database.models import Friendship
from typing import List

class GraphService:
    @staticmethod
    def get_friend_ids(db: Session, user_id: int) -> List[int]:
        """
        Queries the relational graph schema to find all verified friend IDs linked to a specific user.
        Evaluates both user_id_1 and user_id_2 positions due to bi-directional schema layout.
        """
        friends = db.query(Friendship).filter(
            or_(
                Friendship.user_id_1 == user_id,
                Friendship.user_id_2 == user_id
            ),
            Friendship.status == "ACCEPTED"
        ).all()

        friend_ids = []
        for f in friends:
            if f.user_id_1 == user_id:
                friend_ids.append(f.user_id_2)
            else:
                friend_ids.append(f.user_id_1)
                
        return friend_ids

    @staticmethod
    def get_follower_count(db: Session, user_id: int) -> int:
        """
        Returns the total friend volume count for a user profile to guide Fanout strategy decisions.
        """
        return db.query(Friendship).filter(
            or_(Friendship.user_id_1 == user_id, Friendship.user_id_2 == user_id),
            Friendship.status == "ACCEPTED"
        ).count()