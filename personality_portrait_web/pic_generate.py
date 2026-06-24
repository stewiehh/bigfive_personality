import base64
import os
from typing import Literal

import requests

IMAGE_GENERATE_URL = os.getenv(
    "IMAGE_GENERATE_URL", "http://219.146.211.42:28818/api/generate"
)
IMAGE_STYLE = os.getenv("IMAGE_STYLE", "wuxia_pixel")

PersonalityScores = dict[str, int]
Gender = Literal["male", "female"]
GenerateMode = Literal["portrait", "halfbody"]


def call_generate_api(
    personality_scores: PersonalityScores,
    gender: Gender = "male",
    mode: GenerateMode = "halfbody",
) -> dict:
    response = requests.post(
        IMAGE_GENERATE_URL,
        json={
            "personality_scores": personality_scores,
            "body_info": {"gender": gender},
            "style": IMAGE_STYLE,
            "mode": mode,
        },
        timeout=180,
    )
    response.raise_for_status()
    data = response.json()
    if not data["success"]:
        raise RuntimeError(data.get("error") or data.get("message") or "图片生成失败")
    return data


if __name__ == "__main__":
    scores = {
        "openness": 85,
        "conscientiousness": 30,
        "extraversion": 20,
        "agreeableness": 70,
        "neuroticism": 45,
    }
    data = call_generate_api(scores, gender="male", mode="halfbody")
    with open("output.png", "wb") as f:
        f.write(base64.b64decode(data["image_base64"]))
