import { describe, expect, it } from 'vitest';

import { logIdFromSearch } from './useOpenLogId';

describe('logIdFromSearch', () => {
  it('keeps a non-empty row id', () => {
    expect(logIdFromSearch('maestro:abc')).toBe('maestro:abc');
  });

  it('drops missing or empty values', () => {
    expect(logIdFromSearch(undefined)).toBeUndefined();
    expect(logIdFromSearch('')).toBeUndefined();
    expect(logIdFromSearch(1)).toBeUndefined();
  });
});
