import { HttpStatusCode, isAxiosError } from 'axios';
import { z } from 'zod';

import { ApiError } from '@/api/commonRequest';

import { getMissingTreeResource } from '@/utils/treeDetails';

const sideSchema = z.enum(['hash_a', 'hash_b']);

export type CompareMissing = {
  resource: 'tree' | 'branch' | 'commit';
  side?: 'base' | 'compare';
};

const errorBody = (error: unknown): unknown => {
  if (error instanceof ApiError) {
    return error.data;
  }
  if (
    isAxiosError(error) &&
    error.response?.status === HttpStatusCode.NotFound
  ) {
    return error.response.data;
  }
  return undefined;
};

export const getCompareMissing = (
  error: unknown,
): CompareMissing | undefined => {
  const resource = getMissingTreeResource(error);
  if (!resource) {
    return undefined;
  }
  const body = errorBody(error);
  const hash =
    typeof body === 'object' && body !== null && 'hash' in body
      ? body.hash
      : undefined;
  const side = sideSchema.safeParse(hash);
  return {
    resource,
    side: side.success
      ? side.data === 'hash_a'
        ? 'base'
        : 'compare'
      : undefined,
  };
};
