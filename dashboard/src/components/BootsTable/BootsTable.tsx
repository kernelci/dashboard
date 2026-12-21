import type { ColumnDef, SortingState } from '@tanstack/react-table';
import {
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table';

import { useCallback, useEffect, useMemo, useState, type JSX } from 'react';
import type { LinkProps } from '@tanstack/react-router';

import { FormattedMessage, useIntl } from 'react-intl';

import { useOpenLogId } from '@/hooks/useOpenLogId';

import type {
  TestByCommitHash,
  TableStatusOption,
  TableStatusSelection,
  TTestByCommitHashResponse,
} from '@/types/tree/TreeDetails';

import { getStatusGroup } from '@/utils/status';

import { TableBody, TableCell, TableRow } from '@/components/ui/table';

import type { TestHistory } from '@/types/general';

import BaseTable, { TableHead } from '@/components/Table/BaseTable';

import { PaginationInfo } from '@/components/Table/PaginationInfo';
import { useTestIssues } from '@/api/testDetails';
import { useLogData } from '@/hooks/useLogData';
import WrapperTableWithLogSheet from '@/pages/TreeDetails/Tabs/WrapperTableWithLogSheet';
import { usePaginationState } from '@/hooks/usePaginationState';
import { useSortingState } from '@/hooks/useSortingState';

import type { TableKeys } from '@/utils/constants/tables';

import { TableRowMemoized } from '@/components/Table/TableComponents';

import { buildHardwareArray, buildTreeBranch } from '@/utils/table';

import {
  DETAILS_COLUMN_ID,
  MoreDetailsIcon,
  MoreDetailsTableHeader,
} from '@/components/Table/DetailsColumn';
import { TableHeader } from '@/components/Table/TableHeader';

import { TooltipDateTime } from '@/components/TooltipDateTime';
import TooltipHardware from '@/components/Table/TooltipHardware';
import { EMPTY_VALUE } from '@/lib/string';
import { UNKNOWN_STRING } from '@/utils/constants/backend';
import { TableTopFilters } from '@/components/Table/TableTopFilters';

const defaultColumns: ColumnDef<TestByCommitHash>[] = [
  {
    accessorKey: 'path',
    header: ({ column }): JSX.Element => (
      <TableHeader column={column} intlKey="global.path" />
    ),
  },
  {
    accessorKey: 'status',
    filterFn: (row, columnId, filterValue) =>
      !Array.isArray(filterValue) ||
      filterValue.includes(getStatusGroup(row.getValue(columnId))),
    header: ({ column }): JSX.Element => (
      <TableHeader
        column={column}
        intlKey="global.status"
        tooltipId="boots.statusTooltip"
      />
    ),
  },
  {
    accessorKey: 'startTime',
    header: ({ column }): JSX.Element => (
      <TableHeader column={column} intlKey="buildDetails.startTime" />
    ),
    cell: ({ row }): JSX.Element => (
      <TooltipDateTime
        dateTime={row.getValue('startTime')}
        lineBreak={true}
        showLabelTime={true}
        showLabelTZ={true}
      />
    ),
  },
  {
    accessorKey: 'duration',
    header: ({ column }): JSX.Element => (
      <TableHeader column={column} intlKey="global.duration" />
    ),
    cell: ({ row }): string =>
      row.getValue('duration') ? row.getValue('duration') : '-',
  },
  {
    id: 'lab',
    accessorKey: 'lab',
    header: ({ column }): JSX.Element => (
      <TableHeader column={column} intlKey="global.lab" />
    ),
    cell: ({ row }): string => {
      return row.getValue('lab') || UNKNOWN_STRING;
    },
  },
  {
    accessorKey: 'hardware',
    header: ({ column }): JSX.Element => (
      <TableHeader column={column} intlKey="global.hardware" />
    ),
    cell: ({ row }): JSX.Element | string => {
      return <TooltipHardware hardwares={row.original.hardware} />;
    },
  },
  {
    id: DETAILS_COLUMN_ID,
    header: (): JSX.Element => <MoreDetailsTableHeader />,
    cell: (): JSX.Element => <MoreDetailsIcon />,
  },
];

interface IBootsTable {
  tableKey: TableKeys;
  testHistory?: TestHistory[];
  filter: TableStatusSelection;
  columns?: ColumnDef<TestByCommitHash>[];
  getRowLink: (testId: TestHistory['id']) => LinkProps;
  onToggleFilter: (option: TableStatusOption) => void;
  updatePathFilter?: (pathFilter: string) => void;
  currentPathFilter?: string;
}

const DEFAULT_BOOTS_SORTING: SortingState = [{ id: 'path', desc: false }];

// TODO: would be useful if the navigation happened within the table, so the parent component would only be required to pass the navigation url instead of the whole function for the update and the currentPath diffFilter (boots/tests Table)
export function BootsTable({
  tableKey,
  testHistory,
  filter,
  columns = defaultColumns,
  getRowLink,
  onToggleFilter,
  updatePathFilter,
  currentPathFilter,
}: IBootsTable): JSX.Element {
  const { sorting, handleSortingChange } = useSortingState({
    defaultSorting: DEFAULT_BOOTS_SORTING,
  });
  const { pagination, paginationUpdater } = usePaginationState(tableKey);
  const [globalFilter, setGlobalFilter] = useState<string | undefined>(
    currentPathFilter,
  );

  const intl = useIntl();

  const rawData = useMemo(
    (): TTestByCommitHashResponse => ({
      tests: testHistory
        ? testHistory.map((e): TestByCommitHash => {
            if (!e.path) {
              e.path = EMPTY_VALUE;
            }

            return {
              duration: e.duration?.toString() ?? '',
              id: e.id,
              path: e.path,
              startTime: e.start_time,
              status: e.status,
              hardware: buildHardwareArray(
                e.environment_compatible,
                e.environment_misc,
              ),
              treeBranch: buildTreeBranch(e.tree_name, e.git_repository_branch),
              lab: e.lab,
            };
          })
        : [],
    }),
    [testHistory],
  );

  const testsData = useMemo(() => rawData.tests, [rawData]);

  const table = useReactTable({
    data: testsData,
    columns,
    enableSortingRemoval: false,
    onSortingChange: handleSortingChange,
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    onPaginationChange: paginationUpdater,
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    onGlobalFilterChange: setGlobalFilter,
    state: {
      sorting,
      pagination,
      globalFilter,
    },
  });

  const filterCount: Record<TableStatusOption, number> = useMemo(() => {
    const count: Record<TableStatusOption, number> = {
      success: 0,
      failed: 0,
      inconclusive: 0,
    };

    const rowsOriginal = table
      .getPrePaginationRowModel()
      .rows.map(row => row.original);

    const dataFilter = globalFilter ? rowsOriginal : testsData;

    dataFilter.forEach(test => count[getStatusGroup(test.status)]++);

    return count;
  }, [testsData, globalFilter, table]);

  const labels = useMemo(
    () => ({
      success: intl.formatMessage(
        { id: 'global.successCount' },
        { count: filterCount.success },
      ),
      failed: intl.formatMessage(
        { id: 'global.failedCount' },
        { count: filterCount.failed },
      ),
      inconclusive: intl.formatMessage(
        { id: 'global.inconclusiveCount' },
        { count: filterCount.inconclusive },
      ),
    }),
    [intl, filterCount],
  );

  useEffect(() => {
    table.getColumn('status')?.setFilterValue(filter);
  }, [filter, table]);

  const onSearchChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      setGlobalFilter(e.target.value);
      if (updatePathFilter) {
        updatePathFilter(e.target.value);
      }
    },
    [updatePathFilter],
  );

  const groupHeaders = table.getHeaderGroups()[0]?.headers;
  const tableHeaders = useMemo((): JSX.Element[] => {
    return groupHeaders.map(header => {
      const headerComponent = header.isPlaceholder
        ? null
        : // the header must change the icon when sorting changes,
          // but just the column dependency won't trigger the rerender
          // so we pass an unused sorting prop here to force the useMemo dependency
          flexRender(header.column.columnDef.header, {
            ...header.getContext(),
            sorting,
          });
      return (
        <TableHead key={header.id} className="border-b px-2 font-bold">
          {headerComponent}
        </TableHead>
      );
    });
  }, [groupHeaders, sorting]);

  const modelRows = table.getRowModel().rows;

  const sortedItems = useMemo(
    (): TestByCommitHash[] => modelRows.map(row => row.original),
    [modelRows],
  );

  const { currentLogId, setLog } = useOpenLogId();

  const prePaginationRows = table.getPrePaginationRowModel().rows;
  useEffect(() => {
    if (table.getColumn('status')?.getFilterValue() !== filter) {
      return;
    }
    const index = prePaginationRows.findIndex(
      row => row.original.id === currentLogId,
    );
    const { pageIndex, pageSize } = table.getState().pagination;
    const page = Math.floor(index / pageSize);
    if (index !== -1 && page !== pageIndex) {
      table.setPageIndex(page);
    }
  }, [currentLogId, filter, prePaginationRows, table]);

  const currentLog = useMemo(() => {
    const index = sortedItems.findIndex(item => item.id === currentLogId);
    return index === -1 ? undefined : index;
  }, [sortedItems, currentLogId]);

  const activeLogId = currentLog !== undefined ? currentLogId ?? '' : '';

  const onOpenChange = useCallback(() => setLog(undefined), [setLog]);
  const openLogSheet = useCallback(
    (index: number) => setLog(sortedItems[index]?.id),
    [setLog, sortedItems],
  );

  const tableRows = useMemo((): JSX.Element[] | JSX.Element => {
    return modelRows?.length ? (
      modelRows.map((row, idx) => (
        <TableRowMemoized<TestByCommitHash>
          key={idx}
          index={idx}
          row={row}
          openLogSheet={openLogSheet}
          currentLog={currentLog}
          getRowLink={getRowLink}
        />
      ))
    ) : (
      <TableRow key="no-results">
        <TableCell colSpan={columns.length} className="h-24 text-center">
          <FormattedMessage id="global.noResults" />
        </TableCell>
      </TableRow>
    );
  }, [modelRows, getRowLink, openLogSheet, currentLog, columns.length]);

  const handlePreviousItem = useCallback(() => {
    if (currentLog !== undefined && currentLog > 0) {
      setLog(sortedItems[currentLog - 1]?.id);
    }
  }, [setLog, currentLog, sortedItems]);

  const handleNextItem = useCallback(() => {
    if (currentLog !== undefined && currentLog < sortedItems.length - 1) {
      setLog(sortedItems[currentLog + 1]?.id);
    }
  }, [setLog, currentLog, sortedItems]);

  const { data: logData, isLoading } = useLogData(activeLogId, 'test');

  const navigationLogsActions = useMemo(
    () => ({
      nextItem: handleNextItem,
      hasNext:
        typeof currentLog === 'number' && currentLog < sortedItems.length - 1,
      previousItem: handlePreviousItem,
      hasPrevious: !!currentLog,
      isLoading,
    }),
    [
      currentLog,
      isLoading,
      sortedItems.length,
      handleNextItem,
      handlePreviousItem,
    ],
  );

  const currentLinkProps = useMemo(() => {
    return getRowLink(logData?.id ?? '');
  }, [logData?.id, getRowLink]);

  const { data: issues, status, error } = useTestIssues(activeLogId);

  return (
    <WrapperTableWithLogSheet
      currentLog={currentLog}
      logData={logData}
      navigationLogsActions={navigationLogsActions}
      onOpenChange={onOpenChange}
      currentLinkProps={currentLinkProps}
      issues={issues}
      status={status}
      error={error}
    >
      <TableTopFilters
        key="bootsTableSearch"
        labels={labels}
        selection={filter}
        onToggleFilter={onToggleFilter}
        onSearchChange={onSearchChange}
        currentPathFilter={currentPathFilter}
      />
      <BaseTable headerComponents={tableHeaders}>
        <TableBody>{tableRows}</TableBody>
      </BaseTable>
      <PaginationInfo table={table} intlLabel="global.boots" />
    </WrapperTableWithLogSheet>
  );
}
