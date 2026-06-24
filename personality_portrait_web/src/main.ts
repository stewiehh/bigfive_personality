import './style.css';
import { extractFromText, generateImage, predictPersonality, toImageSrc, waitForBackendServices } from './api';
import type { ExtractResult, Gender, GenerateImageResponse, GenerateMode, PersonalityScores, SourceText } from './types';
import { DIMENSION_LABELS } from './types';

const SAMPLE_TEXT = `令狐冲和他同行多日，知他虽十分聪明机智，于文墨书画却不擅长，这时忽然赞起画来，自是另有深意，当即应了一声，走到画前。见画中所绘是一个仙人的背面，墨意淋漓，笔力雄健，令狐冲虽不懂画，却也知确是力作，又见画上题款是“丹青生大醉后泼墨”八字，笔法森严，一笔笔便如长剑的刺划。令狐冲看了一会，说道：“童兄，我一见画上这个‘醉’字，便十分喜欢。这字中画中，更似乎蕴藏着一套极高明的剑术。”他见到这八个字的笔法，以及画中仙人的手势衣折，不禁想到了思过崖后洞石壁上所刻的剑法。
向问天尚未答话，施令威在他二人身后说道：“这位风爷果然是剑术名家。我家四庄主丹青先生说道，那日他大醉后绘此一画，无意中将剑法蕴蓄于内，那是他生平最得意之作，酒醒之后再也绘不出了。风爷居然能从画中看出剑意，四庄主定当引为知己。我进去告知。”说着喜孜孜的走了进去。
向问天咳嗽一声，说道：“风兄弟，原来你懂得书画。”令狐冲道：“我什么也不懂，胡诌几句，碰巧撞中。这位丹青先生倘若和我谈书论画，可要我大大出丑了。”`;

type Step = 'idle' | 'extracting' | 'predicting' | 'generating' | 'done' | 'error';

const state = {
  step: 'idle' as Step,
  error: '',
  servicesReady: false,
  servicesMessage: '正在检查后端服务...',
  extracted: null as ExtractResult | null,
  personality: null as PersonalityScores | null,
  imageResult: null as GenerateImageResponse | null,
};

const app = document.querySelector<HTMLDivElement>('#app')!;

function getRawText(): string {
  return (document.querySelector<HTMLTextAreaElement>('#raw-text')?.value || '').trim();
}

function getCharacterName(): string {
  return (document.querySelector<HTMLInputElement>('#character-name')?.value || '').trim();
}

function getGender(): Gender {
  return (document.querySelector<HTMLSelectElement>('#gender')?.value || 'male') as Gender;
}

function getGenerateMode(): GenerateMode {
  return (document.querySelector<HTMLSelectElement>('#generate-mode')?.value || 'halfbody') as GenerateMode;
}

function setStatus(message: string, type: 'info' | 'error' = 'info') {
  const el = document.querySelector<HTMLDivElement>('#status');
  if (!el) return;
  el.className = `status ${type}`;
  el.textContent = message;
  el.hidden = !message;
}

function renderScores(personality: PersonalityScores | null) {
  const container = document.querySelector<HTMLDivElement>('#scores');
  if (!container) return;

  if (!personality) {
    container.innerHTML = '<p class="placeholder">提交文本后将显示人格分数</p>';
    return;
  }

  container.innerHTML = (Object.keys(DIMENSION_LABELS) as Array<keyof PersonalityScores>)
    .map((key) => {
      const value = personality[key];
      return `
        <div class="score-item">
          <span>${DIMENSION_LABELS[key]}</span>
          <div class="bar"><i style="width:${value}%"></i></div>
          <span>${value}</span>
        </div>
      `;
    })
    .join('');
}

function renderJson(personality: PersonalityScores | null) {
  const box = document.querySelector<HTMLPreElement>('#json-output');
  if (!box) return;
  box.textContent = personality ? JSON.stringify(personality, null, 2) : '暂无数据';
}

function renderExtractPreview(extracted: ExtractResult | null) {
  const box = document.querySelector<HTMLPreElement>('#extract-output');
  if (!box) return;

  if (!extracted) {
    box.textContent = 'DeepSeek 提取后将显示结构化文本';
    return;
  }

  box.textContent = JSON.stringify(
    {
      selected_character: extracted.selected_character,
      scene: extracted.scene,
      behavior: extracted.behavior,
      dialogue: extracted.dialogue,
      inner_thought: extracted.inner_thought,
      all_characters: extracted.characters,
    },
    null,
    2,
  );
}

function renderImage(result: GenerateImageResponse | null) {
  const wrap = document.querySelector<HTMLDivElement>('#image-result');
  if (!wrap) return;

  if (state.step === 'generating') {
    wrap.innerHTML = '<p class="placeholder">正在访问图片生成接口...</p>';
    return;
  }

  if (state.step === 'error' && state.personality) {
    wrap.innerHTML = `<p class="access-result error">访问失败：${state.error}</p>`;
    return;
  }

  if (!result) {
    wrap.innerHTML = '<p class="placeholder">提交后将显示图片生成接口访问结果</p>';
    return;
  }

  const success = result.status === 'ok';
  if (!success) {
    wrap.innerHTML = `<p class="access-result error">访问失败：${result.message}</p>`;
    return;
  }

  const src = toImageSrc(result);
  if (!src) {
    wrap.innerHTML = '<p class="access-result error">访问失败：未返回图片数据</p>';
    return;
  }

  wrap.innerHTML = `
    <p class="access-result success">访问成功</p>
    <img src="${src}" alt="生成画像" />
  `;
}

function render() {
  const submitBtn = document.querySelector<HTMLButtonElement>('#submit-btn');
  if (submitBtn) {
    const busy = state.step === 'extracting' || state.step === 'predicting' || state.step === 'generating';
    submitBtn.disabled = busy || !state.servicesReady;
    submitBtn.textContent = !state.servicesReady
      ? '后端加载中...'
      : state.step === 'extracting'
        ? 'DeepSeek 提取中...'
        : state.step === 'predicting'
          ? '人格提取中...'
          : state.step === 'generating'
            ? '图片生成中...'
            : '提取并生成画像';
  }

  renderExtractPreview(state.extracted);
  renderScores(state.personality);
  renderJson(state.personality);
  renderImage(state.imageResult);

  if (state.step === 'error') {
    setStatus(state.error, 'error');
  } else if (state.step === 'extracting') {
    setStatus('正在调用 DeepSeek 提取场景、行为、对话与心理...');
  } else if (state.step === 'predicting') {
    setStatus('结构化提取完成，正在调用大五人格模型...');
  } else if (state.step === 'generating') {
    setStatus('人格提取完成，正在调用图片生成接口...');
  } else if (state.step === 'done') {
    const character = state.extracted?.selected_character;
    const suffix = character ? `（角色：${character}）` : '';
    setStatus(`流程完成${suffix}`);
  } else if (!state.servicesReady) {
    setStatus(state.servicesMessage);
  } else {
    setStatus('');
  }
}

function mount() {
  app.innerHTML = `
    <header class="page-header">
      <h1>人格画像生成</h1>
      <p>输入长文本 → DeepSeek 结构化提取 → 大五人格模型 → 图片生成</p>
    </header>

    <div class="layout">
      <section class="card">
        <h2>文本输入</h2>
        <div class="field">
          <label for="raw-text">小说段落</label>
          <textarea id="raw-text" class="large" placeholder="粘贴一段包含角色行为、对话或心理描写的小说文本"></textarea>
        </div>
        <div class="field">
          <label for="character-name">目标角色</label>
          <input id="character-name" type="text" placeholder="如：张伟（多角色时必填，单角色可留空）" />
        </div>
        <div class="field-row">
          <div class="field">
            <label for="gender">性别</label>
            <select id="gender">
              <option value="male">男 (male)</option>
              <option value="female">女 (female)</option>
            </select>
          </div>
          <div class="field">
            <label for="generate-mode">生成模式</label>
            <select id="generate-mode">
              <option value="portrait">肖像 (portrait)</option>
              <option value="halfbody" selected>半身 (halfbody)</option>
            </select>
          </div>
        </div>
        <p class="hint">DeepSeek 会从长文本中提取 scene / behavior / dialogue / inner_thought。多人物时请填写要分析的角色姓名。</p>
        <div class="actions">
          <button id="submit-btn" class="primary" type="button">提取并生成画像</button>
          <button id="sample-btn" class="secondary" type="button">填入示例</button>
        </div>
        <div id="status" class="status info" hidden></div>
      </section>

      <section class="card">
        <h2>DeepSeek 提取结果</h2>
        <pre id="extract-output" class="json-box">DeepSeek 提取后将显示结构化文本</pre>
      </section>
    </div>

    <div class="layout" style="margin-top: 20px">
      <section class="card">
        <h2>人格提取结果</h2>
        <div id="scores" class="score-list"></div>
        <pre id="json-output" class="json-box">暂无数据</pre>
      </section>

      <section class="card">
        <h2>图片生成结果</h2>
        <div id="image-result" class="image-wrap">
          <p class="placeholder">提交后将显示图片生成接口访问结果</p>
        </div>
      </section>
    </div>
  `;

  document.querySelector<HTMLButtonElement>('#sample-btn')?.addEventListener('click', () => {
    (document.querySelector<HTMLTextAreaElement>('#raw-text')!).value = SAMPLE_TEXT;
    (document.querySelector<HTMLInputElement>('#character-name')!).value = '令狐冲';
  });

  document.querySelector<HTMLButtonElement>('#submit-btn')?.addEventListener('click', async () => {
    const rawText = getRawText();
    const characterName = getCharacterName();

    if (!rawText) {
      state.step = 'error';
      state.error = '请输入小说段落文本';
      render();
      return;
    }

    state.step = 'extracting';
    state.error = '';
    state.extracted = null;
    state.personality = null;
    state.imageResult = null;
    render();

    try {
      const extracted = await extractFromText(rawText, characterName);
      state.extracted = extracted;

      const input: SourceText = {
        scene: extracted.scene,
        behavior: extracted.behavior,
        dialogue: extracted.dialogue,
        inner_thought: extracted.inner_thought,
      };

      state.step = 'predicting';
      render();

      const personality = await predictPersonality(input);
      state.personality = personality;
      state.step = 'generating';
      render();

      const imageResult = await generateImage(personality, getGender(), getGenerateMode());
      state.imageResult = imageResult;
      state.step = 'done';
      render();
    } catch (err) {
      state.step = 'error';
      state.error = err instanceof Error ? err.message : '请求失败';
      render();
    }
  });

  render();

  void waitForBackendServices((message) => {
    state.servicesMessage = message;
    render();
  }).then((ready) => {
    state.servicesReady = ready;
    state.servicesMessage = ready
      ? ''
      : '后端服务未全部就绪，请确认 npm run dev 正常运行后刷新页面';
    render();
  });
}

mount();
