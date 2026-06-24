export interface SourceText {
  scene: string;
  behavior: string;
  dialogue: string;
  inner_thought: string;
}

export interface ExtractResult extends SourceText {
  selected_character: string;
  characters: string[];
}

export interface PersonalityScores {
  openness: number;
  conscientiousness: number;
  extraversion: number;
  agreeableness: number;
  neuroticism: number;
}

export type Gender = 'male' | 'female';
export type GenerateMode = 'portrait' | 'halfbody';

export interface GenerateImageResponse {
  status: string;
  message: string;
  image_base64: string | null;
  image_mime_type?: string;
}

export const DIMENSION_LABELS: Record<keyof PersonalityScores, string> = {
  openness: '开放性',
  conscientiousness: '尽责性',
  extraversion: '外向性',
  agreeableness: '宜人性',
  neuroticism: '神经质',
};
