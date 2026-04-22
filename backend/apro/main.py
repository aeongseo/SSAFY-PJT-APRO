import os
import redis
from fastapi import FastAPI
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()
r = redis.from_url(os.getenv("REDIS_URL"))

@app.get("/")
def root():
    return {"message": "Hello FastAPI"}