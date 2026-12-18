import { useMatches, useNavigate, useSearch } from '@tanstack/react-router';
import type { ChangeEvent, JSX } from 'react';
import { useCallback, useMemo } from 'react';
import { useIntl } from 'react-intl';
import { HiSearch } from 'react-icons/hi';

import DebounceInput from '@/components/DebounceInput/DebounceInput';
import { CustomDialog } from '@/components/Dialog/CustomDialog';
import { treeListingCleanFullPaths } from '@/utils/constants/treeListing';
import { hwListingCleanFullPaths } from '@/utils/constants/hardwareListing';
import { labsListingCleanFullPaths } from '@/utils/constants/labsListing';

// Relates the type of listing to the corresponding search key
const forwardFields: Record<string, string> = {
  tree: 'treeSearch',
  hardware: 'hardwareSearch',
  issue: 'issueSearch',
  labs: 'labsSearch',
};

interface ISearchData {
  currentSearch?: string;
  searchPlaceholder: string;
  navigateTarget: string;
}

export const SearchBoxNavigate = (): JSX.Element => {
  const matches = useMatches();
  const routeInfo = useMemo(() => {
    const lastMatch = matches[matches.length - 1];
    const cleanFullPath = lastMatch?.fullPath.replace(/\//g, '') ?? '';

    if (treeListingCleanFullPaths.includes(cleanFullPath)) {
      return 'tree';
    }

    if (hwListingCleanFullPaths.includes(cleanFullPath)) {
      return 'hardware';
    }

    if (cleanFullPath === 'issues') {
      return 'issue';
    }

    if (labsListingCleanFullPaths.includes(cleanFullPath)) {
      return 'labs';
    }

    return 'unknown';
  }, [matches]);
  const { formatMessage } = useIntl();

  const { treeSearch, hardwareSearch, issueSearch, labsSearch } = useSearch({
    strict: false,
  });
  const searchData = useMemo((): ISearchData => {
    switch (routeInfo) {
      case 'tree':
        return {
          currentSearch: treeSearch,
          searchPlaceholder: formatMessage({ id: 'tree.searchPlaceholder' }),
          navigateTarget: 'treeSearch',
        };
      case 'hardware':
        return {
          currentSearch: hardwareSearch,
          searchPlaceholder: formatMessage({
            id: 'hardware.searchPlaceholder',
          }),
          navigateTarget: 'hardwareSearch',
        };
      case 'issue':
        return {
          currentSearch: issueSearch,
          searchPlaceholder: formatMessage({
            id: 'issue.searchPlaceholder',
          }),
          navigateTarget: 'issueSearch',
        };
      case 'labs':
        return {
          currentSearch: labsSearch,
          searchPlaceholder: formatMessage({
            id: 'labs.searchPlaceholder',
          }),
          navigateTarget: 'labsSearch',
        };
      default:
        return {
          currentSearch: '',
          searchPlaceholder: '',
          navigateTarget: '',
        };
    }
  }, [
    routeInfo,
    treeSearch,
    formatMessage,
    hardwareSearch,
    issueSearch,
    labsSearch,
  ]);

  const navigate = useNavigate();

  const onInputSearchTextChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const value = e.target.value;
      // using routeInfo as a dependency instead of searchData so that we don't depend on useSearch
      const forwardSearch = { [forwardFields[routeInfo]]: value };

      navigate({
        to: '.',
        search: previousSearch => ({
          ...previousSearch,
          ...forwardSearch,
          page: undefined,
        }),
      });
    },
    [navigate, routeInfo],
  );

  const sharedInput = useMemo(() => {
    return (
      <DebounceInput
        key={`${routeInfo}`}
        debouncedSideEffect={onInputSearchTextChange}
        type="text"
        autoFocus
        startingValue={searchData.currentSearch}
        placeholder={searchData.searchPlaceholder}
      />
    );
  }, [
    onInputSearchTextChange,
    routeInfo,
    searchData.currentSearch,
    searchData.searchPlaceholder,
  ]);

  if (routeInfo === 'unknown') {
    console.error('SearchBoxNavigate shown on an invalid route.');
    console.error('Route is ', matches);
    return <></>;
  }

  return (
    <div className="flex w-full max-w-3xl items-center">
      {/* Mobile: icon button */}
      <CustomDialog
        trigger={
          <button className="min-[475px]:hidden">
            <HiSearch className="size-6" />
          </button>
        }
        content={sharedInput}
        contentClassName="w-9/10 top-10 border-0 bg-transparent p-0 shadow-none min-[475px]:hidden"
        showCloseButton={false}
        showCancel={false}
      />

      {/* Desktop: inline input */}
      <div className="hidden w-full min-[475px]:block">{sharedInput}</div>
    </div>
  );
};
