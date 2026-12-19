import { useCallback, useEffect, useMemo, type JSX } from 'react';

import {
  Link,
  useNavigate,
  useParams,
  useSearch,
} from '@tanstack/react-router';
import { FormattedMessage, useIntl } from 'react-intl';

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/Breadcrumb/Breadcrumb';
import ColoredCircle from '@/components/ColoredCircle/ColoredCircle';
import PageWithTitle from '@/components/PageWithTitle';
import QuerySwitcher from '@/components/QuerySwitcher/QuerySwitcher';
import Tabs from '@/components/Tabs/Tabs';
import type { ITabItem } from '@/components/Tabs/Tabs';
import { MemoizedKcidevCommandButton } from '@/components/Footer/KcidevCommandButton';
import { createTreeCompareCommand } from '@/components/Footer/kcidevCommand';

import { treeDetailsDefaultValues } from '@/routes/_main/tree/$treeId/route';
import { DEFAULT_LISTING_INTERVAL_IN_DAYS } from '@/utils/constants/general';
import { useCommits } from '@/api/commitHistory';
import {
  useTreeCompare,
  useTreeCompareBoots,
  useTreeCompareBuilds,
  useTreeCompareTests,
} from '@/api/treeCompare';

import {
  compareNavigateFrom,
  compareRouteName,
  type CompareBootFailureRow,
  type CompareStatusPair,
  type CompareTestFailureRow,
} from '@/types/tree/TreeCompare';
import type { PossibleTabs } from '@/types/tree/TreeDetails';
import {
  type CompareRange,
  applyStatusPairFilter,
  formatCompareRange,
  mapBootOrTestDiffRows,
  mapBuildDiffRows,
  parseCompareRange,
  readStoredStatusPairs,
  resolveCompareRange,
  resolveStatusPairs,
  serializeStatusPairs,
  writeStoredStatusPairs,
} from '@/utils/treeCompareDiff';

import { CompareQueryError } from './CompareQueryError';
import { CompareStatusPairFilter } from './components/CompareStatusPairFilter';
import {
  CompareBootsFailuresTable,
  CompareBuildsFailuresTable,
} from './components/CompareFailuresTables';
import { CompareTestsGroupedTable } from './components/CompareTestsGroupedTable';
import { CompareSummary } from './components/CompareSummary';
import {
  RevisionSelectorBar,
  type RevisionSide,
  targetRevision,
} from './components/RevisionSelector';

const SHORT_HASH_LENGTH = 7;

const TreeComparePage = (): JSX.Element => {
  const { formatMessage } = useIntl();
  const { treeName, branch } = useParams({ from: compareRouteName });
  const { range, origin, currentPageTab, statusPair } = useSearch({
    from: compareRouteName,
  });
  const { base: baseHash, compare: compareHash } = parseCompareRange(range);
  const navigate = useNavigate({ from: compareNavigateFrom });

  const commitsQuery = useCommits({
    origin,
    gitUrl: '',
    gitBranch: branch,
    treeName,
  });

  const revisions = useMemo(
    () =>
      (commitsQuery.data ?? []).map(commit => ({
        hash: commit.git_commit_hash,
        shortHash: commit.git_commit_hash.slice(0, SHORT_HASH_LENGTH),
        commitName: commit.git_commit_name ?? '',
        date: commit.last_checkout ?? commit.earliest_checkout ?? '',
        tags: commit.git_commit_tags ?? [],
      })),
    [commitsQuery.data],
  );

  const { base: resolvedBase, compare: resolvedCompare } = useMemo(
    () =>
      resolveCompareRange(revisions, { base: baseHash, compare: compareHash }),
    [revisions, baseHash, compareHash],
  );

  const canCompare = Boolean(resolvedBase && resolvedCompare);

  const compareParams = {
    treeName,
    branch,
    hashA: resolvedBase,
    hashB: resolvedCompare,
    origin,
  };

  const compareQuery = useTreeCompare(compareParams);
  const buildsDiffQuery = useTreeCompareBuilds(compareParams);
  const bootsDiffQuery = useTreeCompareBoots(compareParams);
  const testsDiffQuery = useTreeCompareTests(compareParams);

  const updateSearch = useCallback(
    (updates: {
      range?: Partial<CompareRange>;
      currentPageTab?: PossibleTabs;
      statusPair?: string[];
    }) => {
      navigate({
        search: previous => ({
          ...previous,
          range: formatCompareRange({
            ...parseCompareRange(previous.range),
            ...updates.range,
          }),
          currentPageTab:
            updates.currentPageTab ??
            previous.currentPageTab ??
            'global.builds',
          statusPair: updates.statusPair ?? previous.statusPair,
        }),
        params: { treeName, branch },
        resetScroll: false,
      });
    },
    [navigate, treeName, branch],
  );

  useEffect(() => {
    if ((!baseHash || !compareHash) && resolvedBase && resolvedCompare) {
      updateSearch({ range: { base: resolvedBase, compare: resolvedCompare } });
    }
  }, [baseHash, compareHash, resolvedBase, resolvedCompare, updateSearch]);

  const handleSwap = useCallback(() => {
    updateSearch({ range: { base: resolvedCompare, compare: resolvedBase } });
  }, [resolvedBase, resolvedCompare, updateSearch]);

  const handleSideAction = useCallback(
    (side: RevisionSide, action: 'previous' | 'branchHead') => {
      const currentHash = side === 'base' ? resolvedBase : resolvedCompare;
      const nextHash =
        targetRevision(revisions, currentHash, action)?.hash ?? currentHash;
      updateSearch({ range: { [side]: nextHash } });
    },
    [revisions, resolvedBase, resolvedCompare, updateSearch],
  );

  const buildRows = useMemo(
    () => mapBuildDiffRows(buildsDiffQuery.data ?? []),
    [buildsDiffQuery.data],
  );
  const bootRows = useMemo(
    () =>
      mapBootOrTestDiffRows(
        bootsDiffQuery.data ?? [],
        'boot',
      ) as CompareBootFailureRow[],
    [bootsDiffQuery.data],
  );
  const testRows = useMemo(
    () =>
      mapBootOrTestDiffRows(
        testsDiffQuery.data ?? [],
        'test',
      ) as CompareTestFailureRow[],
    [testsDiffQuery.data],
  );

  const storedStatusPairs = useMemo(() => readStoredStatusPairs(), []);
  const statusPairs = useMemo(
    () => resolveStatusPairs(statusPair, storedStatusPairs),
    [statusPair, storedStatusPairs],
  );

  const onStatusPairsChange = useCallback(
    (value: CompareStatusPair[]) => {
      const serialized = serializeStatusPairs(value);
      writeStoredStatusPairs(serialized);
      updateSearch({ statusPair: serialized });
    },
    [updateSearch],
  );

  const filteredBuilds = useMemo(
    () => applyStatusPairFilter(buildRows, statusPairs),
    [buildRows, statusPairs],
  );
  const filteredBoots = useMemo(
    () => applyStatusPairFilter(bootRows, statusPairs),
    [bootRows, statusPairs],
  );
  const filteredTests = useMemo(
    () => applyStatusPairFilter(testRows, statusPairs),
    [statusPairs, testRows],
  );

  const compareError = useCallback(
    (error: Error | null): JSX.Element => (
      <CompareQueryError
        error={error}
        treeName={treeName}
        branch={branch}
        origin={origin}
        baseHash={resolvedBase}
        compareHash={resolvedCompare}
      />
    ),
    [branch, origin, resolvedBase, resolvedCompare, treeName],
  );

  const tabs: ITabItem[] = useMemo(
    () => [
      {
        name: 'global.builds',
        rightElement: (
          <ColoredCircle
            quantity={filteredBuilds.length}
            backgroundClassName="bg-light-red"
          />
        ),
        content: (
          <QuerySwitcher
            status={buildsDiffQuery.status}
            data={buildsDiffQuery.data}
            error={buildsDiffQuery.error}
            customError={compareError(buildsDiffQuery.error)}
          >
            <CompareBuildsFailuresTable rows={filteredBuilds} />
          </QuerySwitcher>
        ),
      },
      {
        name: 'global.boots',
        rightElement: (
          <ColoredCircle
            quantity={filteredBoots.length}
            backgroundClassName="bg-light-red"
          />
        ),
        content: (
          <QuerySwitcher
            status={bootsDiffQuery.status}
            data={bootsDiffQuery.data}
            error={bootsDiffQuery.error}
            customError={compareError(bootsDiffQuery.error)}
          >
            <CompareBootsFailuresTable rows={filteredBoots} />
          </QuerySwitcher>
        ),
      },
      {
        name: 'global.tests',
        rightElement: (
          <ColoredCircle
            quantity={filteredTests.length}
            backgroundClassName="bg-light-red"
          />
        ),
        content: (
          <QuerySwitcher
            status={testsDiffQuery.status}
            data={testsDiffQuery.data}
            error={testsDiffQuery.error}
            customError={compareError(testsDiffQuery.error)}
          >
            <CompareTestsGroupedTable rows={filteredTests} />
          </QuerySwitcher>
        ),
      },
    ],
    [
      bootsDiffQuery.data,
      bootsDiffQuery.error,
      bootsDiffQuery.status,
      buildsDiffQuery.data,
      buildsDiffQuery.error,
      buildsDiffQuery.status,
      filteredBoots,
      filteredBuilds,
      compareError,
      filteredTests,
      testsDiffQuery.data,
      testsDiffQuery.error,
      testsDiffQuery.status,
    ],
  );

  const pageTitle = formatMessage(
    { id: 'title.treeCompare' },
    { treeName: `${treeName}/${branch}` },
  );

  return (
    <PageWithTitle title={pageTitle}>
      <div className="flex flex-col gap-6 pt-8 pb-8">
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbLink to="/tree" state={s => s}>
                <FormattedMessage id="tree.path" />
              </BreadcrumbLink>
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>
              <BreadcrumbLink
                to="/tree/$treeName/$branch/$hash"
                params={{
                  treeName,
                  branch,
                  hash: resolvedCompare,
                }}
                state={s => s}
              >
                <FormattedMessage id="tree.details" />
              </BreadcrumbLink>
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>
              <BreadcrumbPage>
                <FormattedMessage id="treeCompare.breadcrumb" />
              </BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex flex-col gap-2">
            <h1 className="text-dim-black text-2xl font-bold">{pageTitle}</h1>
            <p className="text-dim-gray text-sm">
              <FormattedMessage id="treeCompare.description" />
            </p>
          </div>
          <MemoizedKcidevCommandButton
            command={createTreeCompareCommand({
              origin,
              gitUrl: compareQuery.data?.gitUrl,
              branch,
              hashA: resolvedBase || undefined,
              hashB: resolvedCompare || undefined,
              omittedFilters:
                statusPairs.length > 0 ? ['status-pair filter'] : [],
            })}
          />
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="text-dim-gray text-sm">
              <span className="text-dim-black font-medium">{treeName}</span>
              <span className="mx-2">·</span>
              <span>{branch}</span>
            </div>
            <Link
              to="/tree/$treeName/$branch/$hash"
              params={{ treeName, branch, hash: resolvedCompare }}
              search={{
                ...treeDetailsDefaultValues,
                intervalInDays: DEFAULT_LISTING_INTERVAL_IN_DAYS,
                treeSearch: '',
              }}
              className="text-blue text-sm font-medium hover:underline"
              state={s => s}
            >
              <FormattedMessage id="treeCompare.backToDetails" />
            </Link>
          </div>
          <QuerySwitcher
            status={commitsQuery.status}
            data={commitsQuery.data}
            error={commitsQuery.error}
          >
            <RevisionSelectorBar
              baseHash={resolvedBase}
              compareHash={resolvedCompare}
              revisions={revisions}
              onBaseChange={value => updateSearch({ range: { base: value } })}
              onCompareChange={value =>
                updateSearch({ range: { compare: value } })
              }
              onSideAction={handleSideAction}
              onSwap={handleSwap}
            />
          </QuerySwitcher>
        </div>

        {!canCompare && commitsQuery.status === 'success' && (
          <div className="text-dim-gray rounded-lg border border-gray-200 bg-white px-4 py-6 text-sm">
            <FormattedMessage id="treeCompare.needTwoRevisions" />
          </div>
        )}

        {canCompare && (
          <>
            <QuerySwitcher
              status={compareQuery.status}
              data={compareQuery.data}
              error={compareQuery.error}
              customError={compareError(compareQuery.error)}
            >
              {compareQuery.data && (
                <CompareSummary
                  builds={compareQuery.data.summary.builds}
                  boots={compareQuery.data.summary.boots}
                  tests={compareQuery.data.summary.tests}
                />
              )}
            </QuerySwitcher>

            <section>
              <h2 className="text-dim-black mb-4 text-lg font-semibold">
                <FormattedMessage id="treeCompare.breakdownTitle" />
              </h2>
              <div className="bg-light-blue text-dark-blue mb-4 flex items-start gap-2 rounded-lg px-3 py-2.5 text-sm">
                <FormattedMessage id="treeCompare.drilldownHint" />
              </div>
              <div className="mb-4">
                <CompareStatusPairFilter
                  value={statusPairs}
                  onChange={onStatusPairsChange}
                />
              </div>
              <Tabs
                tabs={tabs}
                value={currentPageTab}
                defaultTab="global.builds"
                onValueChange={value =>
                  updateSearch({ currentPageTab: value as PossibleTabs })
                }
              />
            </section>
          </>
        )}
      </div>
    </PageWithTitle>
  );
};

export default TreeComparePage;
