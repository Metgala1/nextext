import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.broadcast_list import BroadcastList


class BroadcastListRepository:
    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        owner_id: uuid.UUID,
        name: str
    ) -> BroadcastList:
        broadcast_list = BroadcastList(
            owner_id=owner_id,
            name=name
        )
        
        db.add(broadcast_list)
        await db.flush()
        await db.refresh(broadcast_list)
        
        return broadcast_list
    
    @staticmethod
    async def get_owned(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> BroadcastList | None:
        result = await db.execute(
            select(BroadcastList).where(
                BroadcastList.id == broadcast_list_id,
                BroadcastList.owner_id == owner_id
            )
        )
        
        return result.scalar_one_or_none()

    @staticmethod
    async def list_owned(
        db: AsyncSession,
        *,
        owner_id: uuid.UUID
    ) -> list[BroadcastList]:
        result = await db.execute(
            select(BroadcastList)
            .where(BroadcastList.owner_id == owner_id)
            .order_by(
                BroadcastList.updated_at.desc(),
                BroadcastList.id.desc()
            )
        )
        
        return list(result.scalars().all())
    
    @staticmethod
    async def rename(
        db: AsyncSession,
        broadcast_list: BroadcastList,
        *,
        name: str,
    ) -> BroadcastList:
        broadcast_list.name = name
        
        await db.flush()
        await db.refresh(broadcast_list)
        
        return broadcast_list
    
    @staticmethod
    async def delete(
        db: AsyncSession,
        broadcast_list: BroadcastList,
    ) -> None:
        await db.delete(broadcast_list)
        await db.flush()