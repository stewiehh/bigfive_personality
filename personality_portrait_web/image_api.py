"""图片生成 API，转发人格分数到外部生成服务。"""
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pic_generate import call_generate_api

app = FastAPI(title="Personality Image Generation API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


class PersonalityScores(BaseModel):
    openness: int = Field(ge=0, le=100)
    conscientiousness: int = Field(ge=0, le=100)
    extraversion: int = Field(ge=0, le=100)
    agreeableness: int = Field(ge=0, le=100)
    neuroticism: int = Field(ge=0, le=100)


class GenerateRequest(BaseModel):
    personality: PersonalityScores
    gender: Literal["male", "female"] = "male"
    mode: Literal["portrait", "halfbody"] = "halfbody"


@app.get("/")
def root():
    return {"message": "Personality Image Generation API is running."}


@app.post("/generate")
async def generate(request: GenerateRequest):
    try:
        data = call_generate_api(
            request.personality.model_dump(),
            gender=request.gender,
            mode=request.mode,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "status": "ok",
        "message": "图片生成成功",
        "image_base64": data["image_base64"],
        "image_mime_type": data.get("image_mime_type") or "image/png",
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
