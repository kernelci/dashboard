import { describe, expect, it } from 'vitest';

import type { StatusCount } from '@/types/general';

import { groupStatusFromCounts, statusCountToShortStatusCount } from './status';

describe('groupStatusFromCounts', () => {
  it('groups PASS and FAIL counts', () => {
    expect(groupStatusFromCounts({ PASS: 3, FAIL: 2 })).toEqual({
      successCount: 3,
      failedCount: 2,
      inconclusiveCount: 0,
    });
  });

  it('sums every inconclusive status', () => {
    expect(
      groupStatusFromCounts({
        DONE: 1,
        ERROR: 2,
        MISS: 3,
        SKIP: 4,
        NULL: 5,
      }),
    ).toEqual({
      successCount: 0,
      failedCount: 0,
      inconclusiveCount: 15,
    });
  });

  it('treats missing counts as zero', () => {
    expect(groupStatusFromCounts({})).toEqual({
      successCount: 0,
      failedCount: 0,
      inconclusiveCount: 0,
    });
    expect(groupStatusFromCounts()).toEqual({
      successCount: 0,
      failedCount: 0,
      inconclusiveCount: 0,
    });
  });
});

describe('statusCountToShortStatusCount', () => {
  it('maps grouped counts to short status counts', () => {
    const statusCount: StatusCount = {
      PASS: 1,
      FAIL: 2,
      DONE: 3,
      ERROR: 4,
      MISS: 5,
      SKIP: 6,
      NULL: 7,
    };

    expect(statusCountToShortStatusCount(statusCount)).toEqual({
      PASS: 1,
      FAIL: 2,
      INCONCLUSIVE: 25,
    });
  });
});
