export type ExifValue = string | number | null;

export interface PhotoInspection {
  message: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;

  image: {
    format: string;
    width: number;
    height: number;
    aspect_ratio: number;
  };

  exif: {
    Make?: string | null;
    Model?: string | null;
    LensModel?: string | null;

    // These names MUST match FastAPI
    ISO?: ExifValue;
    Aperture?: ExifValue;
    ShutterSpeed?: ExifValue;
    FocalLength?: ExifValue;

    DateTimeOriginal?: string | null;
  };

  metrics: {
    brightness: number;
    contrast: number;
    saturation: number;
    sharpness: number;
  };

  exposure: {
    shadow_clipping: number;
    highlight_clipping: number;
    midtone_percentage: number;
  };

  interpretation: {
    observations: string[];
    possible_issues: string[];
  };

  evaluation: {
    exposure_assessment: string;
    shadow_assessment: string;
    brightness_assessment: string;
  };

  camera_recommendations: {
    setting: string;
    current: string;
    recommendation: string;
    reason: string;
  }[];
    ai_coaching?: AICoachingResponse;
}

export interface AnalysisScore {
  name: string;
  score: number;
}

export type AICoaching = {
  summary: string;

  what_went_well: string[];

  what_to_improve: string[];

  why_it_matters: {
    title: string;
    explanation: string;
  };

  camera_advice: {
    setting: string;
    recommendation: string;
    reason: string;
  }[];

    learning: {
    title: string;
    topic: string;
    explanation: string;
    your_settings: {
      label: string;
      value: string;
    }[];
    what_to_try: string;
  };

  practice_challenge: {
    title: string;
    description: string;
  };
};

export type AICoachingResponse = {
  status: "success" | "error" | "unavailable";

  message?: string;

  coaching?: AICoaching;
};

export interface AnalysisResultData {
  overallScore: number;

  scores: AnalysisScore[];

  strengths: string[];

  improvements: string[];

  whyItMatters: {
    title: string;
    explanation: string;
  };

  practiceChallenge: {
    title: string;
    description: string;
  };
  ai_coaching?: AICoachingResponse;
}
