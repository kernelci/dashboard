import { HttpStatusCode, isAxiosError, type AxiosRequestConfig } from 'axios';

import type { ResponseData } from '@/types/general';

import http from './api';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly data: unknown,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const versionedApiPath = /^\/api\/v\d+(?:\/|$)/;

http.interceptors.request.use(config => {
  const url = config.url;
  if (
    typeof url === 'string' &&
    url.startsWith('/api/') &&
    !versionedApiPath.test(url)
  ) {
    config.url = `/api/v2/${url.slice('/api/'.length)}`;
  }
  return config;
});

http.interceptors.response.use(
  response => response,
  error => {
    if (
      isAxiosError(error) &&
      error.response?.status === HttpStatusCode.NotFound
    ) {
      const data: unknown = error.response.data;
      const body =
        typeof data === 'object' && data !== null
          ? (data as { error?: unknown })
          : undefined;
      const message =
        typeof body?.error === 'string' ? body.error : 'Not found';
      return Promise.reject(new ApiError(`404:${message}`, data));
    }
    return Promise.reject(error);
  },
);

export class RequestData {
  static async get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const res = await http.get<ResponseData<T>>(url, config);

    if (res.data.error) {
      throw new ApiError(`${res.status}:${res.data.error}`, res.data);
    }

    return res.data;
  }

  static async post<T>(
    url: string,
    data?: unknown,
    config?: AxiosRequestConfig,
  ): Promise<T> {
    const res = await http.post<ResponseData<T>>(url, data, config);

    if (res.data.error) {
      throw new ApiError(`${res.status}:${res.data.error}`, res.data);
    }

    return res.data;
  }
}
