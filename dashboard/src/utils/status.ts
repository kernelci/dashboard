import type { Status } from '@/types/database';
import type {
  StatusCount,
  RequiredStatusCount,
  ShortStatusCount,
} from '@/types/general';
import type { AccordionItemBuilds } from '@/types/tree/TreeDetails';

type StatusGroups = 'success' | 'failed' | 'inconclusive';

export type GroupedStatus = {
  successCount: number;
  inconclusiveCount: number;
  failedCount: number;
};

export function groupStatus(counts: StatusCount = {}): GroupedStatus {
  return {
    successCount: counts.PASS ?? 0,
    failedCount: counts.FAIL ?? 0,
    inconclusiveCount:
      (counts.DONE ?? 0) +
      (counts.ERROR ?? 0) +
      (counts.MISS ?? 0) +
      (counts.SKIP ?? 0) +
      (counts.NULL ?? 0),
  };
}

export const getBuildStatusGroup = (
  buildStatus: AccordionItemBuilds['status'],
): StatusGroups => {
  switch (buildStatus) {
    case 'PASS':
      return 'success';
    case 'FAIL':
      return 'failed';
    default:
      return 'inconclusive';
  }
};

export const getStatusGroup = (status: Status): StatusGroups => {
  if (status === 'PASS') {
    return 'success';
  }
  if (status === 'FAIL') {
    return 'failed';
  }
  return 'inconclusive';
};

export function sumStatus(status: StatusCount): number {
  return Object.values(status).reduce(
    (accumulator: number, current) => accumulator + (current ?? 0),
    0,
  );
}

export const statusCountToRequiredStatusCount = (
  statusCount: StatusCount,
): RequiredStatusCount => {
  return {
    PASS: statusCount.PASS ?? 0,
    FAIL: statusCount.FAIL ?? 0,
    MISS: statusCount.MISS ?? 0,
    SKIP: statusCount.SKIP ?? 0,
    ERROR: statusCount.ERROR ?? 0,
    NULL: statusCount.NULL ?? 0,
    DONE: statusCount.DONE ?? 0,
  };
};

export const statusCountToShortStatusCount = (
  statusCount: StatusCount,
): ShortStatusCount => {
  const groupedStatus = groupStatus(statusCount);

  return {
    PASS: groupedStatus.successCount,
    FAIL: groupedStatus.failedCount,
    INCONCLUSIVE: groupedStatus.inconclusiveCount,
  };
};
