from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import get_settings


class Database:
    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None

    async def connect(self) -> None:
        settings = get_settings()
        self.client = AsyncIOMotorClient(settings.mongo_uri)
        self.db = self.client[settings.mongo_db]
        await self.db.command("ping")
        await self.db["documents"].create_index("created_at")
        await self.db["chunks"].create_index([("document_id", 1), ("chunk_index", 1)], unique=True)
        await self.db["queries"].create_index("created_at")

    async def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
        self.client = None
        self.db = None

    def get_database(self) -> AsyncIOMotorDatabase:
        if self.db is None:
            raise RuntimeError("Banco de dados não inicializado")
        return self.db


database = Database()
