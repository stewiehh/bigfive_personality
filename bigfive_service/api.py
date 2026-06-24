import os
import json
import torch
import torch.nn as nn
from transformers import BertTokenizer, BertModel
import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager
import uvicorn

# ---------- 配置 ----------
BASE_MODEL_DIR = "./bigfive_models"
DIMENSIONS = ['openness', 'conscientiousness', 'extraversion', 'agreeableness', 'neuroticism']
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
MAX_LEN = 255
HIDDEN_SIZE = 768

# ---------- 模型结构 ----------
class MultiFeatureBertSingleDim(nn.Module):
    # 此处复制你之前定义的模型类
    # ... (代码保持不变) ...
    def __init__(self, model_name, num_features=4):
        super().__init__()
        self.bert = BertModel.from_pretrained(model_name)
        self.dropout = nn.Dropout(0.1)
        self.classifier = nn.Linear(num_features * HIDDEN_SIZE, 1)
        self.num_features = num_features

    def forward(self, input_ids_list, attention_mask_list):
        feature_vectors = []
        for i in range(self.num_features):
            outputs = self.bert(
                input_ids=input_ids_list[i],
                attention_mask=attention_mask_list[i]
            )
            cls_vec = outputs.pooler_output
            feature_vectors.append(cls_vec)
        combined = torch.cat(feature_vectors, dim=1)
        combined = self.dropout(combined)
        logits = self.classifier(combined)
        return logits

# ---------- 单个模型预测器 ----------
# ---------- 单个模型预测器 ----------
class SingleDimPredictor:
    def __init__(self, model_dir, device=DEVICE):
        self.device = device
        config_path = os.path.join(model_dir, "config.json")
        with open(config_path, "r") as f:
            config = json.load(f)
        self.target_dim = config["target_dim"]
        self.num_features = config.get("num_features", 4)
        self.max_len = MAX_LEN
        model_name = "./bert_model"
        self.model = MultiFeatureBertSingleDim(model_name, num_features=self.num_features)
        weight_path = os.path.join(model_dir, "full_model.pt")
        state_dict = torch.load(weight_path, map_location=self.device)
        self.model.load_state_dict(state_dict)
        self.model.to(self.device)
        self.model.eval()
        self.tokenizer = BertTokenizer.from_pretrained(model_name)
        # 加载 Min-Max 归一化统计量
        norm_stats_path = os.path.join(model_dir, "norm_stats.json")
        with open(norm_stats_path, "r") as f:
            stats = json.load(f)
        self.logit_min = stats["min_logit"]
        self.logit_max = stats["max_logit"]

    # 文本预处理
    def preprocess_text(self, text):
        inputs = self.tokenizer(
            text,
            truncation=True,
            padding="max_length",
            max_length=self.max_len,
            return_tensors="pt"
        )
        return inputs["input_ids"].to(self.device), inputs["attention_mask"].to(self.device)

    # 预测 logits
    def predict_logit(self, scene, behavior, dialogue, inner_thought):
        input_ids_list = []
        attention_mask_list = []
        texts = [scene, behavior, dialogue, inner_thought]
        for t in texts:
            ids, mask = self.preprocess_text(t)
            input_ids_list.append(ids)
            attention_mask_list.append(mask)

        with torch.no_grad():
            logit = self.model(input_ids_list, attention_mask_list)
        return logit

    # 👇 这就是你缺少的核心方法，我帮你补上了
    def predict_prob(self, scene, behavior, dialogue, inner_thought):
        logit = self.predict_logit(scene, behavior, dialogue, inner_thought)
        logit_val = logit.cpu().numpy()[0][0]

        # 最小最大归一化 → 0~1 概率
        norm_val = (logit_val - self.logit_min) / (self.logit_max - self.logit_min)
        norm_val = max(0.0, min(1.0, norm_val))  # 限制范围
        return norm_val

# ---------- 全局变量，用于存储加载后的模型 ----------
predictors = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时加载模型
    print("Loading models...")
    for dim in DIMENSIONS:
        model_dir = os.path.join(BASE_MODEL_DIR + "_" + dim) # 注意：路径拼接可能需要调整
        # 根据你的实际目录结构调整
        model_dir = os.path.join(BASE_MODEL_DIR, f"bigfive_{dim}")
        if not os.path.exists(model_dir):
            raise FileNotFoundError(f"Model directory not found: {model_dir}")
        predictors[dim] = SingleDimPredictor(model_dir, DEVICE)
        print(f"Loaded {dim} model.")
    yield
    # 关闭时清理资源（如果需要）
    print("Shutting down...")

# ---------- 定义请求的数据模型 ----------
class PersonalityRequest(BaseModel):
    scene: str
    behavior: str
    dialogue: str
    inner_thought: str

# ---------- 创建 FastAPI 应用 ----------
app = FastAPI(title="Big Five Personality Prediction API", lifespan=lifespan)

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

@app.get("/")
def root():
    return {"message": "Big Five Personality Prediction API is running."}

@app.post("/predict")
async def predict(request: PersonalityRequest):
    try:
        probs = {}
        for dim, predictor in predictors.items():
            prob = predictor.predict_prob(
                request.scene,
                request.behavior,
                request.dialogue,
                request.inner_thought
            )
            # 这里将小数分数转换为0-100的整数，并四舍五入
            probs[dim] = int(round(prob * 100))
        return probs
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 启动服务 ----------
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)