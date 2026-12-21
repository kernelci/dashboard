import { z, type ZodTypeAny } from 'zod';

import { DEFAULT_LISTING_ITEMS } from '@/utils/constants/general';

import type { Status } from './database';
import type { TTreeDetailsFilter } from './tree/TreeDetails';
import type { THardwareDetailsFilter } from './hardware/hardwareDetails';

export type TPathTests = {
  path_group: string;
  fail_tests: number;
  error_tests: number;
  miss_tests: number;
  pass_tests: number;
  done_tests: number;
  skip_tests: number;
  null_tests: number;
  total_tests: number;
  individual_tests: TIndividualTest[];
  sub_groups?: TPathTests[];
  path_prefix?: string;
  is_leaf_group?: boolean;
};

export type TIndividualTest = {
  id: string;
  path?: string;
  status?: Status;
  start_time?: string;
  duration?: string;
  hardware?: string[];
  treeBranch?: string;
  lab?: string;
  /** Tree compare tables only */
  config?: string;
  arch?: string;
  platform?: string;
  sideA?: string;
  sideB?: string;
  change?: string;
};

interface IEnvironmentMisc {
  platform?: string;
  [key: string]: unknown;
}

export type TreeBranchItem = {
  tree_name?: string;
  git_repository_branch?: string;
};

export type TestHistory = TreeBranchItem & {
  start_time?: string;
  status: Status;
  path?: string;
  id: string;
  duration?: number;
  environment_compatible?: string[];
  environment_misc?: IEnvironmentMisc;
  lab?: string;
  config?: string;
  arch?: string;
  platform?: string;
  sideA?: string;
  sideB?: string;
  change?: string;
};

// TODO: make other endpoints also return the test origin and combine this type with TestHistory
export type TestHistoryWithOrigin = TestHistory & {
  origin: string;
};

export type BuildsTabBuild = {
  id: string;
  origin: string;
  architecture: string;
  config_name: string;
  status: Status;
  start_time: string;
  duration: string;
  compiler: string;
  config_url: string;
  log_url: string;
  git_repository_branch: string;
  git_repository_url: string;
  misc: Record<string, unknown> | null;
  tree_name?: string;
  tree_index?: number;
};

export type BuildsTableBuild = Pick<
  BuildsTabBuild,
  | 'id'
  | 'architecture'
  | 'config_name'
  | 'status'
  | 'start_time'
  | 'duration'
  | 'compiler'
  | 'log_url'
  | 'tree_name'
  | 'git_repository_branch'
  | 'misc'
>;

export type StatusCount = {
  PASS?: number;
  FAIL?: number;
  MISS?: number;
  SKIP?: number;
  ERROR?: number;
  NULL?: number;
  DONE?: number;
};

export type ShortStatusCount = {
  PASS: number;
  FAIL: number;
  INCONCLUSIVE: number;
};

export type RequiredStatusCount = Required<StatusCount>;

export type Architecture = Record<
  string,
  RequiredStatusCount & {
    compilers: string[];
  }
>;

export type ResponseData<T> = T & {
  error?: string;
};

/**
 * @deprecated use StatusCount
 */
export type StatusCounts = {
  [key in Status]: number | undefined;
};

export type PropertyStatusCounts = Record<string, StatusCounts>;

export type ArchCompilerStatus = {
  arch: string;
  compiler: string;
  status: StatusCounts;
};

export const zListingSize = z
  .optional(z.number().min(1).catch(DEFAULT_LISTING_ITEMS))
  .default(DEFAULT_LISTING_ITEMS);

export const zPage = z.number().int().min(1).optional().catch(undefined);

/** Sentinel for an explicit unsorted state when the table default is not unsorted. */
export const TABLE_SORT_UNSORTED = 'none' as const;

/** Flat string for one table; record only when multiple tables share a page. */
export const zTableSortValidator = z
  .union([z.string(), z.record(z.string(), z.string())])
  .optional()
  .catch(undefined);

export type TableSortSearch = z.infer<typeof zTableSortValidator>;

const zIntervalInDaysUncatched = z.number().min(1);

export const makeZIntervalInDays = (
  defaultValue: number,
): z.ZodCatch<z.ZodNumber> => zIntervalInDaysUncatched.catch(defaultValue);

export const DEFAULT_ORIGIN = 'maestro';
export const zOrigin = z.string().default(DEFAULT_ORIGIN).catch(DEFAULT_ORIGIN);

export const getActiveDurationFilter = (value: unknown): number | undefined => {
  if (typeof value !== 'string' && typeof value !== 'number') {
    return undefined;
  }

  if (typeof value === 'string' && value.trim() === '') {
    return undefined;
  }

  const n = Number(value);
  return Number.isFinite(n) && n !== 0 ? n : undefined;
};

const zFilterBoolValue = z.record(z.string(), z.boolean()).optional();
const zFilterNumberValue = z.preprocess(
  getActiveDurationFilter,
  z.number().optional(),
);

export const zFilterObjectsKeys = z.enum([
  'origins',
  'configs',
  'archs',
  'compilers',
  'buildStatus',
  'bootStatus',
  'testStatus',
  'hardware',
  'labs',
  'trees',
  'testPath',
  'bootPath',
  'buildIssue',
  'bootIssue',
  'testIssue',
  'issueCategories',
  'issueOptions',
  'issueCulprits',
  'buildOrigin',
  'bootOrigin',
  'testOrigin',
  'checkoutOrigins',
  'buildLabs',
  'testLabs',
]);

export const zFilterNumberKeys = z.enum([
  'buildDurationMin',
  'buildDurationMax',
  'bootDurationMin',
  'bootDurationMax',
  'testDurationMin',
  'testDurationMax',
]);

export type TFilterKeys =
  | z.infer<typeof zFilterObjectsKeys>
  | z.infer<typeof zFilterNumberKeys>;

export const DEFAULT_DIFF_FILTER = {};
export const zDiffFilter = z
  .union([
    z.object({
      origins: zFilterBoolValue,
      configs: zFilterBoolValue,
      archs: zFilterBoolValue,
      buildStatus: zFilterBoolValue,
      compilers: zFilterBoolValue,
      bootStatus: zFilterBoolValue,
      testStatus: zFilterBoolValue,
      testPath: zFilterBoolValue,
      bootPath: zFilterBoolValue,
      buildDurationMax: zFilterNumberValue,
      buildDurationMin: zFilterNumberValue,
      bootDurationMin: zFilterNumberValue,
      bootDurationMax: zFilterNumberValue,
      testDurationMin: zFilterNumberValue,
      testDurationMax: zFilterNumberValue,
      hardware: zFilterBoolValue,
      labs: zFilterBoolValue,
      trees: zFilterBoolValue,
      buildIssue: zFilterBoolValue,
      bootIssue: zFilterBoolValue,
      testIssue: zFilterBoolValue,
      issueCategories: zFilterBoolValue,
      issueOptions: zFilterBoolValue,
      issueCulprits: zFilterBoolValue,
      buildOrigin: zFilterBoolValue,
      bootOrigin: zFilterBoolValue,
      testOrigin: zFilterBoolValue,
      checkoutOrigins: zFilterBoolValue,
      buildLabs: zFilterBoolValue,
      testLabs: zFilterBoolValue,
    } satisfies Record<TFilterKeys, unknown>),
    z.record(z.string(), z.never()),
  ])
  .default(DEFAULT_DIFF_FILTER)
  .catch(DEFAULT_DIFF_FILTER);

export type TFilter = z.infer<typeof zDiffFilter>;

// {} means the user cleared the filter. These are the untouched defaults.
export const DEFAULT_HARDWARE_DIFF_FILTER: TFilter = {
  checkoutOrigins: { [DEFAULT_ORIGIN]: true },
  buildOrigin: { [DEFAULT_ORIGIN]: true },
};
export type TFilterObjectsKeys = z.infer<typeof zFilterObjectsKeys>;
export type TFilterNumberKeys = z.infer<typeof zFilterNumberKeys>;

export const isTFilterObjectKeys = (key: string): key is TFilterObjectsKeys => {
  return zFilterObjectsKeys.safeParse(key).success;
};

export const isTFilterNumberKeys = (key: string): key is TFilterNumberKeys => {
  return zFilterNumberKeys.safeParse(key).success;
};

export const isTFilterKeys = (key: string): key is TFilterKeys => {
  return isTFilterObjectKeys(key) || isTFilterNumberKeys(key);
};

export type SearchParamsKeys =
  | 'origin'
  | 'intervalInDays'
  | 'currentPageTab'
  | 'tableFilter'
  | 'tableSort'
  | 'diffFilter'
  | 'treeSearch'
  | 'listingSize'
  | 'page'
  | 'hardwareSearch'
  | 'labsSearch'
  | 'issueSearch'
  | 'treeInfo'
  | 'treeIndexes'
  | 'treeCommits'
  | 'treeName'
  | 'gitRepositoryUrl'
  | 'gitBranch'
  | 'gitCommitHash'
  | 'registryFilter'
  | 'startTimestampInSeconds'
  | 'endTimestampInSeconds'
  | 'issueVersion'
  | 'logOpen'
  | 'logId';
export type SearchSchema = Partial<Record<SearchParamsKeys, ZodTypeAny>>;

const requestFilters = {
  hardwareDetails: [
    'hardwareDetails.trees',
    'hardwareDetails.config_name',
    'hardwareDetails.architecture',
    'hardwareDetails.compiler',
    'hardwareDetails.duration_[gte]',
    'hardwareDetails.duration_[lte]',
  ],
  treeDetails: [
    'treeDetails.config_name',
    'treeDetails.architecture',
    'treeDetails.compiler',
    'treeDetails.duration_[gte]',
    'treeDetails.duration_[lte]',
  ],
  test: [
    'test.status',
    'test.duration_[gte]',
    'test.duration_[lte]',
    'test.hardware',
    'boot.status',
    'boot.duration_[gte]',
    'boot.duration_[lte]',
    'build.issue',
    'test.issue',
    'boot.issue',
    'build.status',
    'build.origin',
    'boot.origin',
    'test.origin',
    'test.lab',
    'boot.lab',
    'build.lab',
    'checkout.origin',
  ],
  issueListing: [
    'origin',
    'issue.culprit',
    'issue.categories',
    'issue.options',
  ],
} as const;

type TRequestFiltersKey = keyof typeof requestFilters;
export type TRequestFiltersValues =
  (typeof requestFilters)[TRequestFiltersKey][number];

// Maps from fields that must be send to the request
// to field names used in the filter components
export const filterFieldMap = {
  'hardwareDetails.config_name': 'configs',
  'hardwareDetails.architecture': 'archs',
  'hardwareDetails.compiler': 'compilers',
  'hardwareDetails.duration_[gte]': 'buildDurationMin',
  'hardwareDetails.duration_[lte]': 'buildDurationMax',
  'hardwareDetails.trees': 'trees',
  'treeDetails.config_name': 'configs',
  'treeDetails.architecture': 'archs',
  'treeDetails.compiler': 'compilers',
  'treeDetails.duration_[gte]': 'buildDurationMin',
  'treeDetails.duration_[lte]': 'buildDurationMax',
  'boot.status': 'bootStatus',
  'boot.origin': 'bootOrigin',
  'boot.duration_[gte]': 'bootDurationMin',
  'boot.duration_[lte]': 'bootDurationMax',
  'test.status': 'testStatus',
  'test.origin': 'testOrigin',
  'test.duration_[gte]': 'testDurationMin',
  'test.duration_[lte]': 'testDurationMax',
  'test.hardware': 'hardware',
  'build.issue': 'buildIssue',
  'boot.issue': 'bootIssue',
  'test.issue': 'testIssue',
  'build.status': 'buildStatus',
  'build.origin': 'buildOrigin',
  // The Labs section is global in the UI and lists runtime labs, which builds
  // don't share, so only the test and boot tabs get the selection
  'test.lab': 'labs',
  'boot.lab': 'labs',
  'build.lab': 'buildLabs',
  'checkout.origin': 'checkoutOrigins',
  origin: 'origins',
  'issue.culprit': 'issueCulprits',
  'issue.categories': 'issueCategories',
  'issue.options': 'issueOptions',
} as const satisfies Record<TRequestFiltersValues, TFilterKeys>;

/**
 * Maps a requestFilter
 *
 * as THardwareDetailsFilter | TTreeDetailsFilter
 * from {'treeDetails.config_name': ["value"]}
 * to {'config_name': ["value"]}
 *
 * or as a TFilter
 * from {'treeDetails.config_name': {'value1': true, 'value2': true}}
 * to {'config_name': ['value1', 'value2']}
 *
 * If the target filter is test or issueListing, the prefix won't be removed
 * (such as *test* in "test.hardware" or *boot* in "boot.path")
 */
export const getTargetFilter = (
  requestFilter: THardwareDetailsFilter | TTreeDetailsFilter | TFilter,
  target: TRequestFiltersKey,
): THardwareDetailsFilter | TTreeDetailsFilter => {
  const targetFilter: readonly string[] = requestFilters[target];
  const accumulator: Record<
    string,
    THardwareDetailsFilter | TTreeDetailsFilter
  > = {};

  Object.entries(requestFilter).forEach(([k, v]) => {
    if (!targetFilter.includes(k)) {
      return;
    }

    // TFilter has its values as Record<string, boolean>, while the other types are a direct array.
    // So in the case that v is a Record, the values that we want are the keys of that record.
    if (typeof v === 'object' && v !== null && !Array.isArray(v)) {
      v = Object.keys(v);
    }

    const splitted = k.split('.');
    const field = splitted[splitted.length - 1];
    if (target === 'test' || target === 'issueListing') {
      accumulator[k] = v;
    } else {
      accumulator[field] = v;
    }
  });

  return accumulator;
};

export enum RedirectFrom {
  Tree = 'tree',
  Hardware = 'hardware',
  Issues = 'issues',
}

export type ListingPaths = '/tree' | '/hardware' | '/issues' | '/labs';

export type PossibleMonitorPath = ListingPaths | '/metrics';

export type TreeEntityTypes = 'builds' | 'boots' | 'tests';
