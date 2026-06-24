"""
图片生成服务：转发人格分数与前端选项到外部生成模型。
"""
import os
from typing import Literal

import requests
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

IMAGE_GENERATE_URL = os.getenv(
    "IMAGE_GENERATE_URL", "http://219.146.211.42:28818/api/generate"
)
IMAGE_STYLE = os.getenv("IMAGE_STYLE", "wuxia_pixel")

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


class SourceText(BaseModel):
    scene: str = ""
    behavior: str = ""
    dialogue: str = ""
    inner_thought: str = ""


class PersonalityScores(BaseModel):
    openness: int = Field(ge=0, le=100)
    conscientiousness: int = Field(ge=0, le=100)
    extraversion: int = Field(ge=0, le=100)
    agreeableness: int = Field(ge=0, le=100)
    neuroticism: int = Field(ge=0, le=100)


class GenerateRequest(BaseModel):
    personality: PersonalityScores
    source_text: SourceText | None = None
    gender: Literal["male", "female"] = "male"
    mode: Literal["portrait", "halfbody"] = "halfbody"


DIMENSION_LABELS = {
    "openness": "开放性",
    "conscientiousness": "尽责性",
    "extraversion": "外向性",
    "agreeableness": "宜人性",
    "neuroticism": "神经质",
}

GENDER_LABELS = {"male": "男", "female": "女"}
MODE_LABELS = {"portrait": "肖像", "halfbody": "半身"}


def build_prompt(
    personality: PersonalityScores,
    gender: str,
    mode: str,
    source_text: SourceText | None,
) -> str:
    traits = "，".join(
        f"{DIMENSION_LABELS[k]}{getattr(personality, k)}"
        for k in DIMENSION_LABELS
    )
    parts = [
        f"根据大五人格生成人物画像：{traits}",
        f"性别：{GENDER_LABELS.get(gender, gender)}",
        f"模式：{MODE_LABELS.get(mode, mode)}",
    ]
    if source_text:
        if source_text.scene.strip():
            parts.append(f"场景：{source_text.scene.strip()}")
        if source_text.behavior.strip():
            parts.append(f"行为：{source_text.behavior.strip()}")
        if source_text.dialogue.strip():
            parts.append(f"对话：{source_text.dialogue.strip()}")
        if source_text.inner_thought.strip():
            parts.append(f"内心：{source_text.inner_thought.strip()}")
    return "；".join(parts)


def call_image_model(
    personality: PersonalityScores, gender: str, mode: str
) -> dict:
    payload = {
        "personality_scores": personality.model_dump(),
        "body_info": {"gender": gender},
        "style": IMAGE_STYLE,
        "mode": mode,
    }
    try:
        response = requests.post(IMAGE_GENERATE_URL, json=payload, timeout=180)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502, detail=f"图片生成服务请求失败: {exc}"
        ) from exc

    data = response.json()
    if not data.get("success"):
        raise HTTPException(
            status_code=502,
            detail=data.get("error") or data.get("message") or "图片生成失败",
        )
    return data


@app.get("/")
def root():
    return {"message": "Personality Image Generation API is running."}


@app.post("/generate")
async def generate(request: GenerateRequest):
    prompt = build_prompt(
        request.personality, request.gender, request.mode, request.source_text
    )
    data = call_image_model(request.personality, request.gender, request.mode)

    return {
        "status": "ok",
        "message": "图片生成成功",
        "prompt": prompt,
        "personality": request.personality.model_dump(),
        "image_url": data.get("image_url"),
        "image_base64": data.get("image_base64"),
        "image_mime_type": data.get("image_mime_type") or "image/png",
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
