import type {
  ExtractResult,
  Gender,
  GenerateImageResponse,
  GenerateMode,
  PersonalityScores,
  SourceText,
} from './types';

const BIGFIVE_API = import.meta.env.VITE_BIGFIVE_API_URL || '/api/bigfive';
const IMAGE_API = import.meta.env.VITE_IMAGE_API_URL || '/api/image';
const EXTRACT_API = import.meta.env.VITE_EXTRACT_API_URL || '/api/extract';

async function requestJson<T>(url: string, init: RequestInit, serviceHint: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new Error(`${serviceHint}无法连接，请确认对应后端服务已启动`);
  }

  if (!response.ok) {
    if (response.status === 502) {
      throw new Error(`${serviceHint}未就绪（502），大五人格模型可能仍在加载，请等待终端出现 Uvicorn running on 8000 后重试`);
    }
    throw new Error(await parseError(response));
  }

  return response.json();
}

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data.detail === 'string') return data.detail;
    if (Array.isArray(data.detail)) return data.detail.map((d: { msg?: string }) => d.msg).join('; ');
    return JSON.stringify(data);
  } catch {
    return response.statusText || '请求失败';
  }
}

export async function extractFromText(text: string, characterName: string): Promise<ExtractResult> {
  return requestJson(`${EXTRACT_API}/extract`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, character_name: characterName }),
  }, '文本提取服务');
}

export async function predictPersonality(input: SourceText): Promise<PersonalityScores> {
  return requestJson(`${BIGFIVE_API}/predict`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  }, '大五人格服务（端口 8000）');
}

export async function generateImage(
  personality: PersonalityScores,
  gender: Gender,
  mode: GenerateMode,
): Promise<GenerateImageResponse> {
  return requestJson(`${IMAGE_API}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ personality, gender, mode }),
  }, '图片生成服务（端口 8001）');
}

export function toImageSrc(result: GenerateImageResponse): string | null {
  if (!result.image_base64) return null;
  const mime = result.image_mime_type || 'image/png';
  return `data:${mime};base64,${result.image_base64}`;
}

const SERVICE_CHECKS = [
  { url: `${BIGFIVE_API}/`, label: '大五人格模型' },
  { url: `${EXTRACT_API}/`, label: '文本提取服务' },
  { url: `${IMAGE_API}/`, label: '图片生成服务' },
];

async function isServiceUp(url: string): Promise<boolean> {
  try {
    const response = await fetch(url);
    return response.ok;
  } catch {
    return false;
  }
}

export async function waitForBackendServices(
  onWaiting: (message: string) => void,
  intervalMs = 2000,
  maxAttempts = 90,
): Promise<boolean> {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const pending: string[] = [];
    for (const service of SERVICE_CHECKS) {
      if (!(await isServiceUp(service.url))) {
        pending.push(service.label);
      }
    }
    if (pending.length === 0) return true;
    onWaiting(`等待 ${pending.join('、')} 就绪...（大五人格模型首次加载约需 1 分钟）`);
    await new Promise((resolve) => setTimeout(resolve, intervalMs));
  }
  return false;
}
