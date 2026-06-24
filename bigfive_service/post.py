import requests

# 模型接口地址（和你服务端一致：localhost:8000/predict）
url = "http://localhost:8000/predict"

# 严格按照你服务端的 PersonalityRequest 格式传 JSON
data = {
      "scene": "夜晚，塞外小镇客店，骡队投宿后，陆菲青察觉一批批身负武功之人赶往安西，心生警惕。",
      "behavior": "一长身，张口便欲叫阵[SEP]已换上了夜行装束，但仍是男装[SEP]一副跃跃欲试的神情[SEP]呆了半晌，才忸怩道[SEP]把马一勒，一副要打架不妨上来的神色[SEP]噗嗤一笑[SEP]不好意思说“试试姑娘的宝剑”，就把师父先给拉扯上",
      "dialogue": "“他们干么打我一袖箭？”[SEP]“师父，对面又有人来了。”[SEP]“哪里找来这么一对瘦鬼？”[SEP]“他们姓得真好，绰号也好，可不是一对无常鬼吗？”[SEP]“这对无常鬼要是敢来动我们的手，就让他们试试师父的白龙剑。”",
      "inner_thought": ""
}

# 发送 POST 请求（自动 JSON 格式）
response = requests.post(url, json=data)

# 输出结果
if response.status_code == 200:
    print("✅ 请求成功！")
    print("大五人格预测结果（0-100分）：")
    print(response.json())
else:
    print(f"❌ 请求失败，状态码：{response.status_code}")
    print("错误信息：", response.text)