import { describe, expect, it } from 'vitest';

import { ApiError } from '@/api/commonRequest';

import { getCompareMissing } from './compareMissing';

describe('getCompareMissing', () => {
  it('names the compare revision when hash_b is missing', () => {
    const error = new ApiError('404:Commit not found.', {
      error: 'Commit not found.',
      resource: 'commit',
      hash: 'hash_b',
    });

    expect(getCompareMissing(error)).toEqual({
      resource: 'commit',
      side: 'compare',
    });
  });

  it('names the base revision when hash_a is missing', () => {
    const error = new ApiError('404:Commit not found.', {
      error: 'Commit not found.',
      resource: 'commit',
      hash: 'hash_a',
    });

    expect(getCompareMissing(error)).toEqual({
      resource: 'commit',
      side: 'base',
    });
  });

  it('keeps a missing tree without a side', () => {
    const error = new ApiError('404:Tree not found.', {
      error: 'Tree not found.',
      resource: 'tree',
    });

    expect(getCompareMissing(error)).toEqual({ resource: 'tree' });
  });

  it('ignores an error that is not a missing checkout', () => {
    expect(getCompareMissing(new Error('Request failed'))).toBeUndefined();
  });
});
