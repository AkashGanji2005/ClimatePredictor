export interface Location {
  lat: number;
  lon: number;
}

export interface HazardScore {
  flood: number;
  heat: number;
}

export interface ExplanationItem {
  feature: string;
  importance: number;
  value: number;
}

export interface RiskData {
  score: number;
  hazards: HazardScore;
  explain: {
    flood: ExplanationItem[];
    heat: ExplanationItem[];
  };
}

export interface BatchResultItem {
  lat: number;
  lon: number;
  risk: RiskData;
}

export interface BatchResult {
  results: BatchResultItem[];
} 