// packages/shared/types.ts

export interface AskRequest {
  question: string;
}

export interface AskResponse {
  answer: string;
  model: string;
}