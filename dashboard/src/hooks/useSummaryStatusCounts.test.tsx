// @vitest-environment happy-dom
import { act, type ReactElement } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, describe, expect, it } from 'vitest';

import type { Summary } from '@/types/commonDetails';
import type { StatusCount } from '@/types/general';

import type { GroupedStatus } from '@/utils/status';

import { useSummaryStatusCounts } from './useSummaryStatusCounts';

const roots: Root[] = [];

afterEach(async () => {
  await act(async () => {
    roots.forEach(root => root.unmount());
  });
  roots.length = 0;
  document.body.replaceChildren();
});

const makeSummary = ({
  builds,
  boots,
  tests,
}: {
  builds: StatusCount;
  boots: StatusCount;
  tests: StatusCount;
}): Summary =>
  ({
    builds: { status: builds },
    boots: { status: boots },
    tests: { status: tests },
  }) as unknown as Summary;

async function renderSummary(summary: Summary): Promise<{
  result: () => ReturnType<typeof useSummaryStatusCounts>;
  update: (next: Summary) => Promise<void>;
}> {
  const results: Array<ReturnType<typeof useSummaryStatusCounts>> = [];
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  roots.push(root);

  const Harness = ({ value }: { value: Summary }): null => {
    results.push(useSummaryStatusCounts(value));
    return null;
  };

  const render = async (value: Summary): Promise<void> => {
    await act(async () => {
      root.render(<Harness value={value} />);
    });
  };

  await render(summary);

  return {
    result: (): ReturnType<typeof useSummaryStatusCounts> => {
      const current = results[results.length - 1];
      if (!current) {
        throw new Error('hook did not render');
      }
      return current;
    },
    update: render,
  };
}

const tabGroupedStatus = (tab: ReactElement): GroupedStatus | undefined => {
  const props = tab.props as { preCalculatedGroupedStatus?: GroupedStatus };
  return props.preCalculatedGroupedStatus;
};

describe('useSummaryStatusCounts', () => {
  it('maps each summary section and updates its tab counts', async () => {
    const { result, update } = await renderSummary(
      makeSummary({
        builds: { PASS: 1, FAIL: 2 },
        boots: { PASS: 3, FAIL: 4 },
        tests: { PASS: 5, FAIL: 6 },
      }),
    );

    const initial = result();
    expect(initial.buildStatusCount).toEqual({
      successCount: 1,
      failedCount: 2,
      inconclusiveCount: 0,
    });
    expect(initial.bootStatusCount).toEqual({
      successCount: 3,
      failedCount: 4,
      inconclusiveCount: 0,
    });
    expect(initial.testStatusCount).toEqual({
      successCount: 5,
      failedCount: 6,
      inconclusiveCount: 0,
    });

    expect(tabGroupedStatus(initial.tabsCounts.buildTab)).toEqual(
      initial.buildStatusCount,
    );
    expect(tabGroupedStatus(initial.tabsCounts.bootTab)).toEqual(
      initial.bootStatusCount,
    );
    expect(tabGroupedStatus(initial.tabsCounts.testTab)).toEqual(
      initial.testStatusCount,
    );

    await update(
      makeSummary({
        builds: { PASS: 7, FAIL: 8 },
        boots: { PASS: 9, FAIL: 10 },
        tests: { PASS: 11, FAIL: 12 },
      }),
    );

    const updated = result();
    expect(updated.buildStatusCount).toEqual({
      successCount: 7,
      failedCount: 8,
      inconclusiveCount: 0,
    });
    expect(updated.bootStatusCount).toEqual({
      successCount: 9,
      failedCount: 10,
      inconclusiveCount: 0,
    });
    expect(updated.testStatusCount).toEqual({
      successCount: 11,
      failedCount: 12,
      inconclusiveCount: 0,
    });
  });
});
