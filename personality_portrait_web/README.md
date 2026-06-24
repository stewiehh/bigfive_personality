# 人格画像生成

文本提取 → 大五人格预测 → 图片生成的前端项目。

## 启动

```bash
pip install -r requirements.txt
cd ../bigfive_service && pip install -r requirements.txt && cd ../personality_portrait_web
npm install
npm run dev
```

`npm run dev` 会同时启动：

| 服务 | 端口 |
|------|------|
| 前端 Vite | 5173 |
| 大五人格 `../bigfive_service` | 8000 |
| 文本提取 `extract_api.py` | 8002 |
| 图片生成 `image_api.py` | 8001 |

启动前会自动执行 `pip install -r requirements.txt`（当前 Python 环境需与大五人格共用，例如 `conda activate bigfive_service` 后安装依赖）。

DeepSeek API Key：环境变量 `DEEPSEEK_API_KEY`，或在项目根目录创建 `deepseek_api` 文件。

浏览器打开 http://localhost:5173。**首次启动请等待约 1 分钟**，直到页面按钮从「后端加载中...」变为可点击（大五人格模型加载较慢）。

## 流程

1. 输入小说文本，指定目标角色（多人物时必填）
2. DeepSeek 提取 scene / behavior / dialogue / inner_thought
3. 大五人格模型返回分数
4. 图片服务 POST 生成画像

## 环境变量

复制 `.env.example` 为 `.env` 可修改代理目标。图片远端地址见 `IMAGE_GENERATE_URL`（`pic_generate.py`）。
