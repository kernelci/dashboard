import { describe, expect, it } from 'vitest';

import {
  listingPageFromIndex,
  pageIndexFromSearch,
} from './usePaginationState';

describe('pageIndexFromSearch', () => {
  it('opens page 1 when the param is missing or invalid', () => {
    expect(pageIndexFromSearch(undefined)).toBe(0);
    expect(pageIndexFromSearch(0)).toBe(0);
    expect(pageIndexFromSearch('2')).toBe(0);
  });

  it('converts a 1-based page to a table index', () => {
    expect(pageIndexFromSearch(1)).toBe(0);
    expect(pageIndexFromSearch(2)).toBe(1);
  });
});

describe('listingPageFromIndex', () => {
  it('omits page 1 and writes later pages as 1-based', () => {
    expect(listingPageFromIndex(0)).toBeUndefined();
    expect(listingPageFromIndex(1)).toBe(2);
  });
});
