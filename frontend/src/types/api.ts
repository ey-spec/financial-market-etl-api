export interface ApiErrorDetail {
  code: string;
  message: string;
  details: unknown;
  request_id: string;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface PaginatedMeta {
  total: number;
  limit: number;
  offset: number;
}
