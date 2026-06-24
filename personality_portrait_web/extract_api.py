"""
DeepSeek 文本结构化提取服务。
逻辑参考 generate.py，供前端将长文本拆分为 scene / behavior / dialogue / inner_thought。
"""
import json
import os
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel, Field

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"

EXTRACT_SYSTEM_PROMPT = """你是一个文学文本分析助手。请从用户提供的小说段落中提取以下信息：

1. scene（场景）：时间、地点、环境氛围、当前事件背景。使用简洁、文学性的语言概括。
2. characters（角色列表）：按出场顺序列出每个有独立行为、对话或心理活动的角色。每个角色包含：
   - name：角色姓名（如果没有明确姓名，用"他/她"或"无名者"等临时指代）
   - behavior：**直接摘录或忠实转述**原文中该角色的肢体动作、神态、表情、反应。尽量使用原文的动词短语或短句。如果角色在不同时间点/场景中有多个独立的动作片段，请在片段之间用 `[SEP]` 分隔。不要添加原文没有的形容词、比喻或心理描写。
   - dialogue：该角色说出的原话（包括内心独白、低语、喊叫等），**必须一字不差**，保留原始标点和语气词。如果角色说了多个独立句子，请在句子之间用 `[SEP]` 分隔。
   - inner_thought：该角色的心理描写、内心想法、思绪、感受等。**直接摘录原文中的心理活动描述**。如果原文中有多个独立的心理活动片段，请用 `[SEP]` 分隔。不要自行创作或推测心理。

输出要求：
- 严格输出一个 JSON 对象，不要包含任何额外文字或 markdown 标记。
- JSON 对象必须包含 "scene" 和 "characters" 两个键。
- "characters" 的值是一个数组，每个元素包含 name、behavior、dialogue、inner_thought 四个字段。
- 不要添加原文没有的额外信息，behavior 和 inner_thought 严禁自行发挥文学描写。

现在请按照这个规则处理用户输入。"""


def get_api_key() -> str:
    env_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if env_key:
        return env_key

    script_dir = Path(__file__).parent
    for name in ("deepseek_api", "deepseek_api.txt"):
        key_file = script_dir / name
        if key_file.is_file():
            key = key_file.read_text(encoding="utf-8").strip()
            if key:
                return key

    raise RuntimeError(
        "未找到 DeepSeek API Key。请设置环境变量 DEEPSEEK_API_KEY，"
        "或在项目根目录创建 deepseek_api 文件。"
    )


def normalize_character(raw: dict) -> dict:
    return {
        "name": str(raw.get("name", "")).strip(),
        "behavior": str(raw.get("behavior", "")).strip(),
        "dialogue": str(raw.get("dialogue", "")).strip(),
        "inner_thought": str(raw.get("inner_thought", "")).strip(),
    }


def extract_structured_data(user_text: str, api_key: str, retries: int = 2) -> dict:
    client = OpenAI(api_key=api_key, base_url=DEEPSEEK_BASE_URL)
    messages = [
        {"role": "system", "content": EXTRACT_SYSTEM_PROMPT},
        {"role": "user", "content": user_text.strip()},
    ]

    last_error: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            response = client.chat.completions.create(
                model=DEFAULT_MODEL,
                messages=messages,
                temperature=0.2,
                response_format={"type": "json_object"},
                max_tokens=4000,
            )
            raw = response.choices[0].message.content
            result = json.loads(raw)
            if "scene" not in result or "characters" not in result:
                raise ValueError("缺少 scene 或 characters 字段")
            if not isinstance(result["characters"], list):
                result["characters"] = []
            result["scene"] = str(result.get("scene", "")).strip()
            result["characters"] = [
                normalize_character(ch if isinstance(ch, dict) else {})
                for ch in result["characters"]
            ]
            return result
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
        except Exception as exc:
            last_error = exc

    raise RuntimeError(f"DeepSeek 提取失败: {last_error}")


def match_character(characters: list[dict], character_name: str) -> dict:
    if not characters:
        raise ValueError("文本中未识别到任何角色")

    name = character_name.strip()
    if not name:
        if len(characters) == 1:
            return characters[0]
        names = [c["name"] for c in characters if c["name"]]
        raise ValueError(f"文本包含多个角色，请指定要提取的角色。识别到：{', '.join(names)}")

    for ch in characters:
        if ch["name"] == name:
            return ch

    lower = name.lower()
    for ch in characters:
        if ch["name"].lower() == lower:
            return ch

    for ch in characters:
        ch_name = ch["name"]
        if name in ch_name or ch_name in name:
            return ch

    names = [c["name"] for c in characters if c["name"]]
    raise ValueError(f"未找到角色「{character_name}」。识别到：{', '.join(names)}")


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1)
    character_name: str = ""


class ExtractResponse(BaseModel):
    scene: str
    behavior: str
    dialogue: str
    inner_thought: str
    selected_character: str
    characters: list[str]


app = FastAPI(title="DeepSeek Text Extract API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "DeepSeek text extract API is running."}


@app.post("/extract", response_model=ExtractResponse)
async def extract(request: ExtractRequest):
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="文本不能为空")

    try:
        api_key = get_api_key()
        data = extract_structured_data(text, api_key)
        selected = match_character(data["characters"], request.character_name)
        names = [c["name"] for c in data["characters"] if c["name"]]

        return ExtractResponse(
            scene=data["scene"],
            behavior=selected["behavior"],
            dialogue=selected["dialogue"],
            inner_thought=selected["inner_thought"],
            selected_character=selected["name"],
            characters=names,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"提取失败: {exc}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
