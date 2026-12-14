import { useMemo } from 'react';

import { GroupedTestStatus } from '@/components/Status/Status';
import type { TabRightElementRecord } from '@/components/Tabs/Tabs';

import type { Summary } from '@/types/commonDetails';

import type { GroupedStatus } from '@/utils/status';
import { groupStatusFromCounts } from '@/utils/status';

type SummaryStatusCounts = {
  buildStatusCount: GroupedStatus;
  bootStatusCount: GroupedStatus;
  testStatusCount: GroupedStatus;
  tabsCounts: TabRightElementRecord;
};

export const useSummaryStatusCounts = (
  summary?: Summary,
): SummaryStatusCounts => {
  const { buildStatusCount, bootStatusCount, testStatusCount } = useMemo(
    () => ({
      buildStatusCount: groupStatusFromCounts(summary?.builds.status),
      bootStatusCount: groupStatusFromCounts(summary?.boots.status),
      testStatusCount: groupStatusFromCounts(summary?.tests.status),
    }),
    [summary?.builds.status, summary?.boots.status, summary?.tests.status],
  );

  const tabsCounts = useMemo(
    (): TabRightElementRecord => ({
      buildTab: (
        <GroupedTestStatus
          preCalculatedGroupedStatus={buildStatusCount}
          hideInconclusive
        />
      ),
      bootTab: (
        <GroupedTestStatus
          preCalculatedGroupedStatus={bootStatusCount}
          hideInconclusive
        />
      ),
      testTab: (
        <GroupedTestStatus
          preCalculatedGroupedStatus={testStatusCount}
          hideInconclusive
        />
      ),
    }),
    [bootStatusCount, buildStatusCount, testStatusCount],
  );

  return {
    buildStatusCount,
    bootStatusCount,
    testStatusCount,
    tabsCounts,
  };
};
