export interface StudentDTO {
  id: string;
  name: string;
}

export interface DocumentDTO {
  id: string;
  fileName: string;
  hashValue: string;
  issueDate: string;
  studentId: string;
}

export interface VerificationResultDTO {
  authentic: boolean;
  status: string;
  documentId?: string;
  message: string;
}

export interface TamperedRegionDTO {
  x: number;
  y: number;
  w: number;
  h: number;
  score: number;
  area_label: string;
  reason: string;
}

export interface PageAnalysisDTO {
  page: number;
  score: number;
  original_data_uri: string;
  heatmap_data_uri: string;
  text_similarity?: number | null;
  regions: TamperedRegionDTO[];
}

export interface MlAnalysisResponseDTO {
  mode: 'blind' | 'reference' | string;
  model_used: string;
  suspected_tamper: boolean;
  confidence: number;
  signals: string[];
  disclaimer: string;
  pages: PageAnalysisDTO[];
}
