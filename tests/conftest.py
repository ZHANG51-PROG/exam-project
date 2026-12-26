import os

os.environ["DATABASE_URL"] = (
    "mysql+aiomysql://root:123456@127.0.0.1:3306/exam_project_test?charset=utf8mb4"
)

import pytest_asyncio

from app.db import Base, engine


@pytest_asyncio.fixture(autouse=True)
async def reset_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

