from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 任务 4 会在这里调用 Base.metadata.create_all(bind=engine) 建表
    yield


app = FastAPI(title="图书管理系统", lifespan=lifespan)


@app.get("/api/health", tags=["健康检查"])
def health():
    return {"status": "ok"}
