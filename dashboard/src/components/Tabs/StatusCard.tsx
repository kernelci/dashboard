import { memo, useCallback, useMemo, type JSX } from 'react';

import { useIntl } from 'react-intl';

import BaseCard, { type IBaseCard } from '@/components/Cards/BaseCard';
import StatusChartMemoized, {
  Colors,
} from '@/components/StatusChart/StatusCharts';

import type { TFilterObjectsKeys } from '@/types/general';
import type { Summary } from '@/types/commonDetails';

import { groupStatusFromCounts } from '@/utils/status';

interface IStatusCard {
  title: IBaseCard['title'];
  statusCounts?: Summary['builds']['status'] | Summary['tests']['status'];
  filterStatusKey?: TFilterObjectsKeys;
  toggleFilterBySection?: (
    value: string,
    filterSection: TFilterObjectsKeys,
  ) => void;
}

const StatusCard = ({
  title,
  statusCounts,
  filterStatusKey,
  toggleFilterBySection,
}: IStatusCard): JSX.Element => {
  const { formatMessage } = useIntl();

  const groupedStatusCounts = useMemo(
    () => groupStatusFromCounts(statusCounts),
    [statusCounts],
  );

  const totalCount = useMemo(() => {
    if (!statusCounts) {
      return 0;
    }

    return Object.values(statusCounts).reduce(
      (accumulator: number, count) => accumulator + (count ?? 0),
      0,
    );
  }, [statusCounts]);

  const handleLegendClick = useCallback(
    (value: string) => {
      if (!toggleFilterBySection || !filterStatusKey) {
        return;
      }
      switch (value) {
        case formatMessage({ id: 'global.success' }):
          toggleFilterBySection('PASS', filterStatusKey);
          break;
        case formatMessage({ id: 'global.failed' }):
          toggleFilterBySection('FAIL', filterStatusKey);
          break;
        default:
          ['DONE', 'ERROR', 'MISS', 'NULL', 'SKIP'].forEach(
            inconclusiveStatus =>
              toggleFilterBySection(inconclusiveStatus, filterStatusKey),
          );
      }
    },
    [formatMessage, toggleFilterBySection, filterStatusKey],
  );

  return (
    <BaseCard
      title={title}
      content={
        <StatusChartMemoized
          pieCentralLabel={formatMessage({ id: 'global.executed' })}
          pieCentralDescription={<>{totalCount}</>}
          onLegendClick={
            toggleFilterBySection && filterStatusKey
              ? handleLegendClick
              : undefined
          }
          elements={[
            {
              value: groupedStatusCounts.successCount,
              label: 'global.success',
              color: Colors.Green,
            },
            {
              value: groupedStatusCounts.failedCount,
              label: 'global.failed',
              color: Colors.Red,
            },
            {
              value: groupedStatusCounts.inconclusiveCount,
              label: 'global.inconclusive',
              color: Colors.Gray,
            },
          ]}
        />
      }
    />
  );
};

export const MemoizedStatusCard = memo(StatusCard);
