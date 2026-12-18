import type { TFilter } from '@/types/general';
import type { PossibleTabs } from '@/types/tree/TreeDetails';

type ListingSearch = Record<string, unknown>;

export const buildHardwareDetailsSearch = ({
  previousSearch,
  currentPageTab,
  startTimestampInSeconds,
  endTimestampInSeconds,
  newDiffFilter,
}: {
  previousSearch: ListingSearch;
  currentPageTab: PossibleTabs;
  // Undefined keeps st/et out of the URL, so details falls back to its default window.
  startTimestampInSeconds?: number;
  endTimestampInSeconds?: number;
  newDiffFilter?: TFilter;
}): ListingSearch => {
  const {
    treeIndexes: _treeIndexes,
    treeCommits: _treeCommits,
    treeName: _treeName,
    gitRepositoryUrl: _gitRepositoryUrl,
    gitBranch: _gitBranch,
    gitCommitHash: _gitCommitHash,
    tableSort: _tableSort,
    registryFilter: _registryFilter,
    page: _page,
    ...searchWithoutTreeParams
  } = previousSearch;

  const previousDiffFilter =
    (searchWithoutTreeParams.diffFilter as Record<string, unknown>) ?? {};

  return {
    ...searchWithoutTreeParams,
    currentPageTab,
    startTimestampInSeconds,
    endTimestampInSeconds,
    diffFilter: { ...previousDiffFilter, ...newDiffFilter },
  };
};
