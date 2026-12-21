import { useEffect, useState } from 'react';

import type { Updater, PaginationState } from '@tanstack/react-table';
import { useNavigate, useSearch } from '@tanstack/react-router';

import type { TableKeys } from '@/utils/constants/tables';

import { ItemsPerPageValues } from '@/utils/constants/general';

import { useFeatureFlag } from './useFeatureFlag';

const DEFAULT_PAGINATION_STATE = { pageIndex: 0, pageSize: 10 } as const;

const DEFAULT_LISTING_SIZE = 10;

const LISTING_PAGE_TABLES: ReadonlySet<TableKeys> = new Set([
  'treeListing',
  'hardwareListing',
  'labsListing',
  'issueListing',
]);

const findClosestGreaterNumber = (sortedList: number[], x: number): number => {
  for (let i = 0; i < sortedList.length; i++) {
    if (sortedList[i] >= x) {
      return sortedList[i];
    }
  }

  return sortedList.slice(-1)[0] ?? DEFAULT_LISTING_SIZE;
};

export const pageIndexFromSearch = (page: unknown): number => {
  if (typeof page !== 'number' || !Number.isInteger(page) || page < 1) {
    return 0;
  }
  return page - 1;
};

export const listingPageFromIndex = (pageIndex: number): number | undefined =>
  pageIndex > 0 ? pageIndex + 1 : undefined;

export const clampPageIndex = (
  pageIndex: number,
  rowCount: number,
  pageSize: number,
): number => Math.min(pageIndex, Math.ceil(rowCount / pageSize) - 1);

export const usePaginationState = (
  selectedTable: TableKeys,
  defaultValue?: number,
  rowCount?: number,
): {
  pagination: PaginationState;
  paginationUpdater: (updater: Updater<PaginationState>) => void;
} => {
  const { showDev } = useFeatureFlag();
  const persistPage = LISTING_PAGE_TABLES.has(selectedTable);
  const search = useSearch({ strict: false });
  const navigate = useNavigate();
  const [pagination, setPagination] = useState<PaginationState>(() => {
    if (defaultValue) {
      const pageSize = findClosestGreaterNumber(
        ItemsPerPageValues,
        defaultValue,
      );
      return { pageIndex: DEFAULT_PAGINATION_STATE.pageIndex, pageSize };
    }

    const storageData = window.localStorage.getItem(selectedTable);
    if (storageData && showDev) {
      try {
        return { pageIndex: 0, pageSize: JSON.parse(storageData) };
      } catch {
        return DEFAULT_PAGINATION_STATE;
      }
    }
    return DEFAULT_PAGINATION_STATE;
  });

  const urlPageIndex = persistPage
    ? pageIndexFromSearch('page' in search ? search.page : undefined)
    : pagination.pageIndex;
  const pageIndex =
    persistPage && rowCount
      ? clampPageIndex(urlPageIndex, rowCount, pagination.pageSize)
      : urlPageIndex;
  const paginationState: PaginationState = {
    pageIndex,
    pageSize: pagination.pageSize,
  };

  useEffect(() => {
    if (!persistPage || !rowCount || pageIndex === urlPageIndex) {
      return;
    }

    void navigate({
      to: '.',
      search: prev => ({
        ...prev,
        page: listingPageFromIndex(pageIndex),
      }),
      state: s => s,
      replace: true,
    });
  }, [navigate, pageIndex, persistPage, rowCount, urlPageIndex]);

  const paginationUpdater = (updater: Updater<PaginationState>): void => {
    if (!persistPage) {
      setPagination(prev => {
        const newState =
          typeof updater === 'function' ? updater(prev) : updater;
        try {
          const serializedState = JSON.stringify(newState.pageSize);
          window.localStorage.setItem(selectedTable, serializedState);
        } catch {
          // If there's an error in serializing the newState, this value won't be saved
        }

        return newState;
      });
      return;
    }

    const next =
      typeof updater === 'function' ? updater(paginationState) : updater;

    if (next.pageSize !== paginationState.pageSize) {
      if (showDev) {
        try {
          window.localStorage.setItem(
            selectedTable,
            JSON.stringify(next.pageSize),
          );
        } catch {
          // If there's an error in serializing the page size, this value won't be saved
        }
      }
      setPagination(prev => ({ ...prev, pageSize: next.pageSize }));
      return;
    }

    if (next.pageIndex === paginationState.pageIndex) {
      return;
    }

    void navigate({
      to: '.',
      search: prev => ({
        ...prev,
        page: listingPageFromIndex(next.pageIndex),
      }),
      state: s => s,
      replace: true,
    });
  };

  if (!persistPage) {
    return showDev
      ? { pagination, paginationUpdater }
      : { pagination, paginationUpdater: setPagination };
  }

  return { pagination: paginationState, paginationUpdater };
};
